import argparse
import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .config import settings
from .database import Base, SessionLocal, engine
from .models import Category, Event, Registration, User
from .security import hash_password

CATEGORIES = [
    ("workshops", "Workshops", "#0f766e"),
    ("tech-talks", "Tech Talks", "#2563eb"),
    ("careers", "Careers", "#f59e0b"),
    ("social", "Social", "#db2777"),
    ("sports", "Sports", "#16a34a"),
    ("arts", "Arts", "#7c3aed"),
]

# Days from today, so the demo always has upcoming events to RSVP to.
DEMO_EVENTS = [
    ("Intro to Git & GitHub", "workshops", "Lab 204", 30, 5),
    ("FastAPI Fundamentals", "workshops", "Room 101", 40, 7),
    ("JavaScript Study Jam", "workshops", "Library Hub", 25, 10),
    ("Design Systems 101", "tech-talks", "Studio B", 50, 12),
    ("Cloud Deployment Clinic", "tech-talks", "Auditorium", 80, 14),
    ("Campus Hack Night", "social", "Innovation Hall", 120, 18),
    ("React Components Lab", "workshops", "Lab 204", 30, 21),
    ("Career Panel: Junior Devs", "careers", "Main Theater", 100, 25),
    ("Winter Concert", "arts", "Main Theater", 150, 28),
    ("5K Campus Run", "sports", "Sports Field", 200, 32),
]


def _get_or_create_user(session: Session, email: str, role: str, password: str) -> User:
    normalized = email.strip().lower()
    user = session.scalar(select(User).where(User.email == normalized))
    if user is None:
        user = User(email=normalized, password_hash=hash_password(password), role=role)
        session.add(user)
        session.flush()
    return user


def seed(with_events: bool) -> None:
    with SessionLocal() as session:
        admin = _get_or_create_user(
            session,
            str(settings.admin_email),
            "admin",
            settings.admin_password,
        )
        admin.role = "admin"

        organizer = admin
        member = None
        if settings.seed_demo_users:
            organizer = _get_or_create_user(
                session,
                str(settings.demo_organizer_email),
                "organizer",
                settings.demo_password,
            )
            organizer.role = "organizer"
            member = _get_or_create_user(
                session,
                str(settings.demo_member_email),
                "member",
                settings.demo_password,
            )
            member.role = "member"

        categories: dict[str, Category] = {}
        for slug, name, color in CATEGORIES:
            category = session.scalar(select(Category).where(Category.slug == slug))
            if category is None:
                category = Category(slug=slug, name=name, color=color)
                session.add(category)
                session.flush()
            categories[slug] = category

        if with_events and not session.scalar(select(func.count()).select_from(Event)):
            created: list[Event] = []
            today = datetime.date.today()
            for title, slug, venue, capacity, days_ahead in DEMO_EVENTS:
                event = Event(
                    title=title,
                    date=today + datetime.timedelta(days=days_ahead),
                    venue=venue,
                    description=f"Join us for {title.lower()} at {venue}.",
                    capacity=capacity,
                    category_id=categories[slug].id,
                    owner_id=organizer.id,
                )
                session.add(event)
                created.append(event)
            session.flush()

            if member is not None:
                for event in created[:2]:
                    session.add(Registration(event_id=event.id, user_id=member.id, status="going"))

        session.commit()


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed users, categories, and demo events.")
    parser.add_argument(
        "--no-events", action="store_true", help="Create users and categories only."
    )
    parser.add_argument(
        "--create-tables",
        action="store_true",
        help="Create tables from the models first (SQLite development only).",
    )
    args = parser.parse_args()

    if args.create_tables:
        if not settings.database_url.startswith("sqlite"):
            raise SystemExit(
                "--create-tables is only for SQLite. Use `alembic upgrade head` instead."
            )
        Base.metadata.create_all(engine)
        print("Created tables directly from the models (SQLite development mode).")

    seed(with_events=settings.seed_events and not args.no_events)
    print(f"Seed complete. Admin: {settings.admin_email}")
    if settings.seed_demo_users:
        print(f"Demo organizer: {settings.demo_organizer_email}")
        print(f"Demo member: {settings.demo_member_email}")


if __name__ == "__main__":
    main()
