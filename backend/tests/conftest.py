import datetime
import os
from collections.abc import Generator

# Configure the app before importing it: tests must never hit PostgreSQL or
# the real rate limiter.
os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("JWT_SECRET", "test-secret")
os.environ.setdefault("RATE_LIMIT_ENABLED", "false")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models import Category, User
from app.rate_limit import reset_rate_limits
from app.security import hash_password

TEST_PASSWORD = "secret123"


@pytest.fixture(autouse=True)
def _clean_rate_limiter() -> Generator[None, None, None]:
    reset_rate_limits()
    yield
    reset_rate_limits()


@pytest.fixture()
def db_engine():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)


@pytest.fixture()
def db_session(db_engine) -> Generator[Session, None, None]:
    TestingSession = sessionmaker(bind=db_engine, autoflush=False, expire_on_commit=False)
    with TestingSession() as session:
        yield session


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def _create_user(db_session: Session, email: str, role: str) -> User:
    user = User(
        email=email,
        password_hash=hash_password(TEST_PASSWORD),
        role=role,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture()
def admin(db_session: Session) -> User:
    return _create_user(db_session, "admin@test.dev", "admin")


@pytest.fixture()
def organizer(db_session: Session) -> User:
    return _create_user(db_session, "organizer@test.dev", "organizer")


@pytest.fixture()
def member(db_session: Session) -> User:
    return _create_user(db_session, "member@test.dev", "member")


@pytest.fixture()
def category(db_session: Session) -> Category:
    item = Category(slug="workshops", name="Workshops", color="#0f766e")
    db_session.add(item)
    db_session.commit()
    db_session.refresh(item)
    return item


def login_headers(client: TestClient, email: str, password: str = TEST_PASSWORD) -> dict[str, str]:
    response = client.post(
        "/api/v1/auth/login",
        data={"username": email, "password": password},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def login_tokens(client: TestClient, email: str, password: str = TEST_PASSWORD) -> dict:
    response = client.post(
        "/api/v1/auth/login",
        data={"username": email, "password": password},
    )
    assert response.status_code == 200, response.text
    return response.json()


@pytest.fixture()
def admin_headers(client: TestClient, admin: User) -> dict[str, str]:
    return login_headers(client, admin.email)


@pytest.fixture()
def organizer_headers(client: TestClient, organizer: User) -> dict[str, str]:
    return login_headers(client, organizer.email)


@pytest.fixture()
def member_headers(client: TestClient, member: User) -> dict[str, str]:
    return login_headers(client, member.email)


def make_event_payload(**overrides) -> dict:
    payload = {
        "title": "Study Jam",
        "date": (datetime.date.today() + datetime.timedelta(days=7)).isoformat(),
        "venue": "Library Hub",
        "description": "Bring questions and a laptop.",
        "capacity": 50,
    }
    payload.update(overrides)
    return payload
