import datetime
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..audit import record_audit
from ..config import settings
from ..database import get_db
from ..errors import AppError
from ..mailer import send_password_reset
from ..models import PasswordResetToken, RefreshToken, User
from ..rate_limit import rate_limit
from ..schemas import (
    ChangePasswordIn,
    ForgotPasswordIn,
    Message,
    RefreshIn,
    ResetPasswordIn,
    Role,
    TokenPair,
    UserOut,
    UserRegister,
)
from ..security import (
    as_utc,
    create_access_token,
    get_current_user,
    hash_password,
    hash_token,
    new_opaque_token,
    utcnow,
    verify_password,
)

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


def _issue_token_pair(
    db: Session,
    user: User,
    request: Request,
    family_id: uuid.UUID | None = None,
) -> TokenPair:
    raw_refresh, refresh_hash = new_opaque_token()
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=refresh_hash,
            family_id=family_id or uuid.uuid4(),
            expires_at=utcnow() + datetime.timedelta(days=settings.refresh_token_days),
            user_agent=(request.headers.get("user-agent") or "")[:255],
            ip=request.client.host if request.client else "",
        )
    )
    return TokenPair(
        access_token=create_access_token(user.id),
        refresh_token=raw_refresh,
        expires_in=settings.access_token_minutes * 60,
    )


def _revoke_all_refresh_tokens(db: Session, user_id: uuid.UUID) -> None:
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=utcnow())
    )


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(
    payload: UserRegister,
    db: Annotated[Session, Depends(get_db)],
    _: None = Depends(rate_limit("register")),
) -> User:
    email = str(payload.email).strip().lower()
    existing = db.scalar(select(User).where(User.email == email))
    if existing is not None:
        raise AppError(409, "email_taken", "An account with that email already exists.")

    user = User(email=email, password_hash=hash_password(payload.password), role=Role.member)
    db.add(user)
    db.flush()
    record_audit(
        db,
        actor_id=user.id,
        action="user.register",
        entity_type="user",
        entity_id=user.id,
    )
    db.commit()
    db.refresh(user)
    return user


@router.post("/login", response_model=TokenPair)
def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    _: None = Depends(rate_limit("login")),
) -> TokenPair:
    email = form.username.strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    if user is None or not user.is_active or not verify_password(form.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    pair = _issue_token_pair(db, user, request)
    record_audit(
        db,
        actor_id=user.id,
        action="user.login",
        entity_type="user",
        entity_id=user.id,
    )
    db.commit()
    return pair


@router.post("/refresh", response_model=TokenPair)
def refresh(
    payload: RefreshIn,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    _: None = Depends(rate_limit("refresh")),
) -> TokenPair:
    record = db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == hash_token(payload.refresh_token))
    )
    if record is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid refresh token.")

    if record.revoked_at is not None:
        # A rotated token came back. Treat it as theft and cut off the whole
        # family, including the newest token the attacker may be holding.
        db.execute(
            update(RefreshToken)
            .where(
                RefreshToken.family_id == record.family_id,
                RefreshToken.revoked_at.is_(None),
            )
            .values(revoked_at=utcnow())
        )
        db.commit()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Refresh token was already used.")

    if as_utc(record.expires_at) <= utcnow():
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Refresh token has expired.")

    user = db.get(User, record.user_id)
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Account is not active.")

    record.revoked_at = utcnow()
    pair = _issue_token_pair(db, user, request, family_id=record.family_id)
    db.commit()
    return pair


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    payload: RefreshIn,
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    record = db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == hash_token(payload.refresh_token))
    )
    if record is not None and record.revoked_at is None:
        record.revoked_at = utcnow()
        db.commit()
    # Always 204: a logout should not reveal whether the token existed.
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/me", response_model=UserOut)
def me(user: Annotated[User, Depends(get_current_user)]) -> User:
    return user


@router.post("/change-password", response_model=Message)
def change_password(
    payload: ChangePasswordIn,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Message:
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Current password is incorrect.")

    user.password_hash = hash_password(payload.new_password)
    _revoke_all_refresh_tokens(db, user.id)
    record_audit(
        db,
        actor_id=user.id,
        action="user.password_change",
        entity_type="user",
        entity_id=user.id,
    )
    db.commit()
    return Message(message="Password changed. Please sign in again.")


@router.post("/forgot-password", response_model=Message, status_code=status.HTTP_202_ACCEPTED)
def forgot_password(
    payload: ForgotPasswordIn,
    db: Annotated[Session, Depends(get_db)],
    _: None = Depends(rate_limit("forgot-password")),
) -> Message:
    email = str(payload.email).strip().lower()
    user = db.scalar(select(User).where(User.email == email))

    if user is not None and user.is_active:
        raw_token, token_hash = new_opaque_token()
        db.add(
            PasswordResetToken(
                user_id=user.id,
                token_hash=token_hash,
                expires_at=utcnow() + datetime.timedelta(minutes=settings.password_reset_minutes),
            )
        )
        db.commit()
        send_password_reset(user.email, raw_token)

    # Same response for known and unknown emails, so the endpoint cannot be
    # used to discover which accounts exist.
    return Message(message="If that email has an account, a reset link is on its way.")


@router.post("/reset-password", response_model=Message)
def reset_password(
    payload: ResetPasswordIn,
    db: Annotated[Session, Depends(get_db)],
    _: None = Depends(rate_limit("reset-password")),
) -> Message:
    record = db.scalar(
        select(PasswordResetToken).where(PasswordResetToken.token_hash == hash_token(payload.token))
    )
    if record is None or record.used_at is not None or as_utc(record.expires_at) <= utcnow():
        raise AppError(400, "invalid_reset_token", "This reset link is invalid or has expired.")

    user = db.get(User, record.user_id)
    if user is None or not user.is_active:
        raise AppError(400, "invalid_reset_token", "This reset link is invalid or has expired.")

    user.password_hash = hash_password(payload.new_password)
    record.used_at = utcnow()
    _revoke_all_refresh_tokens(db, user.id)
    record_audit(
        db,
        actor_id=user.id,
        action="user.password_reset",
        entity_type="user",
        entity_id=user.id,
    )
    db.commit()
    return Message(message="Password reset. You can sign in with the new password.")
