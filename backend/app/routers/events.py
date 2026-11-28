import datetime
import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from ..audit import record_audit
from ..database import get_db
from ..errors import AppError
from ..models import Category, Event, Registration, User
from ..schemas import (
    CategoryOut,
    EventIn,
    EventOut,
    EventPage,
    EventUpdate,
    RegistrationOut,
    RegistrationStatus,
)
from ..security import (
    can_manage_event,
    get_current_user,
    get_optional_user,
    require_organizer,
)

router = APIRouter(prefix="/api/v1/events", tags=["events"])

SortField = Literal["date", "title", "created_at"]
SortOrder = Literal["asc", "desc"]
SORT_COLUMNS = {"date": Event.date, "title": Event.title, "created_at": Event.created_at}


def _to_event_out(
    event: Event,
    registered_count: int,
    my_rsvp: RegistrationStatus | None,
) -> EventOut:
    return EventOut(
        id=event.id,
        title=event.title,
        date=event.date,
        venue=event.venue,
        description=event.description,
        category=CategoryOut.model_validate(event.category) if event.category else None,
        capacity=event.capacity,
        registered_count=registered_count,
        is_full=event.capacity is not None and registered_count >= event.capacity,
        my_rsvp=my_rsvp,
        owner_id=event.owner_id,
        created_at=event.created_at,
    )


def _registered_count(db: Session, event_id: uuid.UUID) -> int:
    return (
        db.scalar(
            select(func.count())
            .select_from(Registration)
            .where(
                Registration.event_id == event_id,
                Registration.status == RegistrationStatus.going.value,
            )
        )
        or 0
    )


def _my_rsvp(db: Session, event_id: uuid.UUID, user: User | None) -> RegistrationStatus | None:
    if user is None:
        return None
    registration = db.scalar(
        select(Registration).where(
            Registration.event_id == event_id,
            Registration.user_id == user.id,
            Registration.status == RegistrationStatus.going.value,
        )
    )
    return RegistrationStatus.going if registration else None


def _event_out(db: Session, event: Event, user: User | None) -> EventOut:
    return _to_event_out(event, _registered_count(db, event.id), _my_rsvp(db, event.id, user))


def _get_event_or_404(db: Session, event_id: uuid.UUID) -> Event:
    event = db.get(Event, event_id)
    if event is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Event not found.")
    return event


def _ensure_category_exists(db: Session, category_id: uuid.UUID | None) -> None:
    if category_id is not None and db.get(Category, category_id) is None:
        raise AppError(422, "unknown_category", "That category does not exist.")


@router.get("", response_model=EventPage)
def list_events(
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User | None, Depends(get_optional_user)],
    search: Annotated[str, Query(max_length=80)] = "",
    category: Annotated[str | None, Query(max_length=40)] = None,
    upcoming: bool = False,
    sort: SortField = "date",
    order: SortOrder = "asc",
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 10,
) -> EventPage:
    filters = []
    needle = search.strip().lower()
    if needle:
        filters.append(
            func.lower(Event.title).contains(needle, autoescape=True)
            | func.lower(Event.venue).contains(needle, autoescape=True)
            | func.lower(Event.description).contains(needle, autoescape=True)
        )
    if category:
        filters.append(Event.category.has(Category.slug == category))
    if upcoming:
        filters.append(Event.date >= datetime.date.today())

    total = db.scalar(select(func.count()).select_from(Event).where(*filters)) or 0

    # One grouped count for the whole page instead of one query per card.
    going = Registration.status == RegistrationStatus.going.value
    counts = (
        select(Registration.event_id, func.count(Registration.id).label("registered_count"))
        .where(going)
        .group_by(Registration.event_id)
        .subquery()
    )
    column = SORT_COLUMNS[sort]
    ordered = column.asc() if order == "asc" else column.desc()
    stmt = (
        select(Event, func.coalesce(counts.c.registered_count, 0))
        .outerjoin(counts, counts.c.event_id == Event.id)
        .where(*filters)
        .order_by(ordered, Event.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    rows = db.execute(stmt).all()

    my_rsvps: dict[uuid.UUID, RegistrationStatus] = {}
    if user is not None and rows:
        event_ids = [event.id for event, _ in rows]
        registrations = db.scalars(
            select(Registration).where(
                Registration.user_id == user.id,
                Registration.event_id.in_(event_ids),
                Registration.status == RegistrationStatus.going.value,
            )
        )
        my_rsvps = {
            registration.event_id: RegistrationStatus.going for registration in registrations
        }

    items = [_to_event_out(event, count, my_rsvps.get(event.id)) for event, count in rows]
    return EventPage(items=items, total=total, page=page, page_size=page_size)


@router.get("/next", response_model=EventOut | None)
def next_event(
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User | None, Depends(get_optional_user)],
) -> EventOut | None:
    event = db.scalar(
        select(Event)
        .where(Event.date >= datetime.date.today())
        .order_by(Event.date, Event.id)
        .limit(1)
    )
    return _event_out(db, event, user) if event else None


@router.get("/{event_id}", response_model=EventOut)
def get_event(
    event_id: uuid.UUID,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User | None, Depends(get_optional_user)],
) -> EventOut:
    return _event_out(db, _get_event_or_404(db, event_id), user)


@router.post("", response_model=EventOut, status_code=status.HTTP_201_CREATED)
def create_event(
    payload: EventIn,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_organizer)],
) -> EventOut:
    _ensure_category_exists(db, payload.category_id)
    event = Event(**payload.model_dump(), owner_id=user.id)
    db.add(event)
    db.flush()
    record_audit(
        db,
        actor_id=user.id,
        action="event.create",
        entity_type="event",
        entity_id=event.id,
        details={"title": event.title},
    )
    db.commit()
    db.refresh(event)
    return _event_out(db, event, user)


@router.patch("/{event_id}", response_model=EventOut)
def update_event(
    event_id: uuid.UUID,
    payload: EventUpdate,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_organizer)],
) -> EventOut:
    event = _get_event_or_404(db, event_id)
    if not can_manage_event(user, event):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You can only edit your own events.")

    changes = payload.model_dump(exclude_unset=True)
    if "category_id" in changes:
        _ensure_category_exists(db, changes["category_id"])
    for field, value in changes.items():
        setattr(event, field, value)

    record_audit(
        db,
        actor_id=user.id,
        action="event.update",
        entity_type="event",
        entity_id=event.id,
        details={"fields": sorted(changes)},
    )
    db.commit()
    db.refresh(event)
    return _event_out(db, event, user)


@router.delete("/{event_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_event(
    event_id: uuid.UUID,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_organizer)],
) -> Response:
    event = _get_event_or_404(db, event_id)
    if not can_manage_event(user, event):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You can only delete your own events.")

    # SQLite does not enforce ON DELETE by default, so remove children here.
    db.execute(delete(Registration).where(Registration.event_id == event.id))
    record_audit(
        db,
        actor_id=user.id,
        action="event.delete",
        entity_type="event",
        entity_id=event.id,
        details={"title": event.title},
    )
    db.delete(event)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put("/{event_id}/rsvp", response_model=EventOut)
def rsvp(
    event_id: uuid.UUID,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
) -> EventOut:
    # Locking the event row makes "two people grabbed the last seat" safe on
    # PostgreSQL: the second request waits until the first one commits.
    event = db.scalar(select(Event).where(Event.id == event_id).with_for_update())
    if event is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Event not found.")
    if event.date < datetime.date.today():
        raise AppError(409, "event_passed", "This event has already happened.")

    registration = db.scalar(
        select(Registration).where(
            Registration.event_id == event.id,
            Registration.user_id == user.id,
        )
    )
    if registration is not None and registration.status == RegistrationStatus.going.value:
        return _event_out(db, event, user)

    registered = _registered_count(db, event.id)
    if event.capacity is not None and registered >= event.capacity:
        raise AppError(409, "event_full", "This event is full.")

    if registration is None:
        db.add(Registration(event_id=event.id, user_id=user.id, status=RegistrationStatus.going))
    else:
        registration.status = RegistrationStatus.going
        registration.cancelled_at = None

    record_audit(
        db,
        actor_id=user.id,
        action="event.rsvp",
        entity_type="event",
        entity_id=event.id,
    )
    db.commit()
    return _event_out(db, event, user)


@router.delete("/{event_id}/rsvp", status_code=status.HTTP_204_NO_CONTENT)
def cancel_rsvp(
    event_id: uuid.UUID,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
) -> Response:
    event = _get_event_or_404(db, event_id)
    registration = db.scalar(
        select(Registration).where(
            Registration.event_id == event.id,
            Registration.user_id == user.id,
            Registration.status == RegistrationStatus.going.value,
        )
    )
    if registration is not None:
        registration.status = RegistrationStatus.cancelled
        registration.cancelled_at = datetime.datetime.now(datetime.UTC)
        record_audit(
            db,
            actor_id=user.id,
            action="event.rsvp_cancel",
            entity_type="event",
            entity_id=event.id,
        )
        db.commit()
    # Idempotent: cancelling twice is not an error.
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{event_id}/registrations", response_model=list[RegistrationOut])
def list_registrations(
    event_id: uuid.UUID,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_organizer)],
) -> list[RegistrationOut]:
    event = _get_event_or_404(db, event_id)
    if not can_manage_event(user, event):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "You can only view the guest list for your own events.",
        )

    rows = db.execute(
        select(Registration, User.email)
        .join(User, User.id == Registration.user_id)
        .where(Registration.event_id == event.id)
        .order_by(Registration.created_at)
    ).all()
    return [
        RegistrationOut(
            id=registration.id,
            event_id=registration.event_id,
            user_id=registration.user_id,
            user_email=email,
            status=RegistrationStatus(registration.status),
            created_at=registration.created_at,
        )
        for registration, email in rows
    ]
