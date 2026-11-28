import datetime
import uuid
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator


class Role(StrEnum):
    admin = "admin"
    organizer = "organizer"
    member = "member"


class RegistrationStatus(StrEnum):
    going = "going"
    cancelled = "cancelled"


class UserRegister(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    email: EmailStr
    password: str = Field(min_length=10, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    role: Role
    created_at: datetime.datetime


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class RefreshIn(BaseModel):
    refresh_token: str = Field(min_length=10, max_length=200)


class ChangePasswordIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=10, max_length=128)


class ForgotPasswordIn(BaseModel):
    email: EmailStr


class ResetPasswordIn(BaseModel):
    token: str = Field(min_length=10, max_length=200)
    new_password: str = Field(min_length=10, max_length=128)


class Message(BaseModel):
    message: str


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    slug: str
    name: str
    color: str


class EventIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(min_length=3, max_length=80)
    date: datetime.date
    venue: str = Field(min_length=2, max_length=80)
    description: str = Field(default="", max_length=500)
    category_id: uuid.UUID | None = None
    capacity: int | None = Field(default=None, ge=1, le=10_000)


class EventUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str | None = Field(default=None, min_length=3, max_length=80)
    date: datetime.date | None = None
    venue: str | None = Field(default=None, min_length=2, max_length=80)
    description: str | None = Field(default=None, max_length=500)
    category_id: uuid.UUID | None = None
    capacity: int | None = Field(default=None, ge=1, le=10_000)

    @model_validator(mode="before")
    @classmethod
    def keep_required_fields_filled(cls, data: object) -> object:
        if isinstance(data, dict):
            for field in ("title", "date", "venue", "description"):
                if field in data and data[field] is None:
                    raise ValueError(f"{field} cannot be null")
        return data


class EventOut(BaseModel):
    id: uuid.UUID
    title: str
    date: datetime.date
    venue: str
    description: str
    category: CategoryOut | None
    capacity: int | None
    registered_count: int
    is_full: bool
    my_rsvp: RegistrationStatus | None
    owner_id: uuid.UUID
    created_at: datetime.datetime


class EventPage(BaseModel):
    items: list[EventOut]
    total: int
    page: int
    page_size: int


class RegistrationOut(BaseModel):
    id: uuid.UUID
    event_id: uuid.UUID
    user_id: uuid.UUID
    user_email: EmailStr
    status: RegistrationStatus
    created_at: datetime.datetime


class AuditLogOut(BaseModel):
    id: uuid.UUID
    actor_id: uuid.UUID | None
    actor_email: EmailStr | None
    action: str
    entity_type: str
    entity_id: str
    details: dict[str, Any]
    request_id: str | None
    created_at: datetime.datetime


class AuditPage(BaseModel):
    items: list[AuditLogOut]
    total: int
    page: int
    page_size: int
