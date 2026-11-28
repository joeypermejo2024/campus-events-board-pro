from conftest import TEST_PASSWORD, login_tokens
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.config import settings
from app.models import AuditLog, PasswordResetToken, RefreshToken, User


def login(client: TestClient, email: str, password: str = TEST_PASSWORD):
    return client.post("/api/v1/auth/login", data={"username": email, "password": password})


def test_health_and_readiness(client: TestClient):
    assert client.get("/api/health").json() == {"status": "ok"}
    ready = client.get("/api/ready")
    assert ready.status_code == 200
    assert ready.json() == {"status": "ready"}


def test_login_returns_access_and_refresh_tokens(client: TestClient, admin):
    response = login(client, admin.email)
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["refresh_token"]
    assert body["expires_in"] == settings.access_token_minutes * 60


def test_login_is_case_insensitive_on_email(client: TestClient, admin):
    assert login(client, admin.email.upper()).status_code == 200


def test_login_rejects_wrong_password_in_error_envelope(client: TestClient, admin):
    response = login(client, admin.email, "wrong-password")
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
    assert response.headers["x-request-id"]
    error = response.json()["error"]
    assert error["code"] == "unauthorized"
    assert error["message"] == "Incorrect email or password."
    assert error["request_id"]


def test_login_rejects_unknown_email(client: TestClient):
    assert login(client, "nobody@test.dev").status_code == 401


def test_me_requires_token(client: TestClient):
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_me_returns_current_user(client: TestClient, admin, admin_headers):
    response = client.get("/api/v1/auth/me", headers=admin_headers)
    assert response.status_code == 200
    assert response.json()["email"] == admin.email
    assert response.json()["role"] == "admin"


def test_me_rejects_garbage_token(client: TestClient):
    response = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer not-a-jwt"})
    assert response.status_code == 401


def test_register_creates_a_member(client: TestClient):
    response = client.post(
        "/api/v1/auth/register",
        json={"email": "new@test.dev", "password": "long-enough-password"},
    )
    assert response.status_code == 201, response.text
    assert response.json()["role"] == "member"
    assert login(client, "new@test.dev", "long-enough-password").status_code == 200


def test_register_rejects_duplicate_email(client: TestClient, member):
    response = client.post(
        "/api/v1/auth/register",
        json={"email": member.email.upper(), "password": "long-enough-password"},
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "email_taken"


def test_register_validates_password_length(client: TestClient):
    response = client.post(
        "/api/v1/auth/register",
        json={"email": "short@test.dev", "password": "short"},
    )
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert error["details"][0]["field"] == "password"


def test_refresh_rotates_the_token(client: TestClient, member):
    tokens = login_tokens(client, member.email)
    first_refresh = tokens["refresh_token"]

    response = client.post("/api/v1/auth/refresh", json={"refresh_token": first_refresh})
    assert response.status_code == 200
    assert response.json()["refresh_token"] != first_refresh

    assert (
        client.post("/api/v1/auth/refresh", json={"refresh_token": first_refresh}).status_code
        == 401
    )


def test_reusing_a_refresh_token_revokes_the_whole_family(client: TestClient, member):
    first_refresh = login_tokens(client, member.email)["refresh_token"]
    second_refresh = client.post(
        "/api/v1/auth/refresh", json={"refresh_token": first_refresh}
    ).json()["refresh_token"]

    # Reusing the old token looks like theft, so the newest token dies too.
    assert (
        client.post("/api/v1/auth/refresh", json={"refresh_token": first_refresh}).status_code
        == 401
    )
    assert (
        client.post("/api/v1/auth/refresh", json={"refresh_token": second_refresh}).status_code
        == 401
    )


def test_logout_revokes_refresh_token(client: TestClient, member):
    refresh_token = login_tokens(client, member.email)["refresh_token"]
    assert (
        client.post("/api/v1/auth/logout", json={"refresh_token": refresh_token}).status_code == 204
    )
    assert (
        client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token}).status_code
        == 401
    )


def test_change_password_requires_current_password(client: TestClient, member_headers):
    response = client.post(
        "/api/v1/auth/change-password",
        json={"current_password": "wrong", "new_password": "brand-new-password"},
        headers=member_headers,
    )
    assert response.status_code == 400


def test_change_password_revokes_sessions(client: TestClient, member, member_headers):
    refresh_token = login_tokens(client, member.email)["refresh_token"]

    response = client.post(
        "/api/v1/auth/change-password",
        json={"current_password": TEST_PASSWORD, "new_password": "brand-new-password"},
        headers=member_headers,
    )
    assert response.status_code == 200

    assert login(client, member.email, TEST_PASSWORD).status_code == 401
    assert login(client, member.email, "brand-new-password").status_code == 200
    assert (
        client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token}).status_code
        == 401
    )


def test_password_reset_flow(
    client: TestClient,
    member,
    db_session,
    monkeypatch,
):
    sent: dict[str, str] = {}

    def capture_email(to: str, token: str) -> None:
        sent["to"] = to
        sent["token"] = token

    monkeypatch.setattr("app.routers.auth.send_password_reset", capture_email)
    old_refresh = login_tokens(client, member.email)["refresh_token"]

    response = client.post("/api/v1/auth/forgot-password", json={"email": member.email})
    assert response.status_code == 202
    assert sent["to"] == member.email
    assert sent["token"]

    reset = client.post(
        "/api/v1/auth/reset-password",
        json={"token": sent["token"], "new_password": "reset-password-123"},
    )
    assert reset.status_code == 200

    assert login(client, member.email, TEST_PASSWORD).status_code == 401
    assert login(client, member.email, "reset-password-123").status_code == 200
    assert (
        client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh}).status_code == 401
    )
    assert (
        client.post(
            "/api/v1/auth/reset-password",
            json={"token": sent["token"], "new_password": "another-password-123"},
        ).status_code
        == 400
    )


def test_forgot_password_does_not_reveal_unknown_accounts(client: TestClient, monkeypatch):
    called = False

    def capture_email(to: str, token: str) -> None:
        nonlocal called
        called = True

    monkeypatch.setattr("app.routers.auth.send_password_reset", capture_email)
    response = client.post("/api/v1/auth/forgot-password", json={"email": "missing@test.dev"})
    assert response.status_code == 202
    assert called is False


def test_reset_token_is_stored_hashed(client: TestClient, member, db_session, monkeypatch):
    sent: dict[str, str] = {}

    def capture_email(to: str, token: str) -> None:
        sent["token"] = token

    monkeypatch.setattr("app.routers.auth.send_password_reset", capture_email)
    client.post("/api/v1/auth/forgot-password", json={"email": member.email})

    stored = db_session.scalars(select(PasswordResetToken)).all()
    assert len(stored) == 1
    assert stored[0].token_hash != sent["token"]


def test_login_rate_limit(client: TestClient, admin, monkeypatch):
    monkeypatch.setattr(settings, "rate_limit_enabled", True)
    monkeypatch.setattr(settings, "auth_rate_limit_per_minute", 2)

    assert login(client, admin.email).status_code == 200
    assert login(client, admin.email).status_code == 200
    response = login(client, admin.email)
    assert response.status_code == 429
    assert response.headers["retry-after"]
    assert response.json()["error"]["code"] == "too_many_requests"


def test_refresh_tokens_are_stored_hashed(client: TestClient, member, db_session):
    raw = login_tokens(client, member.email)["refresh_token"]
    stored = db_session.scalars(select(RefreshToken)).all()
    assert len(stored) == 1
    assert stored[0].token_hash != raw


def test_registration_is_audited(client: TestClient, db_session):
    response = client.post(
        "/api/v1/auth/register",
        json={"email": "audit@test.dev", "password": "long-enough-password"},
    )
    assert response.status_code == 201
    user = db_session.scalar(select(User).where(User.email == "audit@test.dev"))
    entry = db_session.scalar(select(AuditLog).where(AuditLog.action == "user.register"))
    assert user is not None
    assert entry is not None
    assert entry.request_id
