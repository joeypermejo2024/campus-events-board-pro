from functools import lru_cache
from pathlib import Path

from pydantic import EmailStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "postgresql+psycopg://campus:campus@localhost:5432/campus_events"
    environment: str = "development"
    log_level: str = "INFO"

    # Auth
    jwt_secret: str = "dev-only-change-me"
    access_token_minutes: int = 15
    refresh_token_days: int = 14
    password_reset_minutes: int = 30

    admin_email: EmailStr = "admin@example.com"
    admin_password: str = "change-me-now"
    demo_organizer_email: EmailStr = "organizer@example.com"
    demo_member_email: EmailStr = "member@example.com"
    demo_password: str = "demo-password-123"
    seed_demo_users: bool = True
    seed_events: bool = True

    # Abuse protection. In-memory by design; see README before running
    # more than one API process.
    rate_limit_enabled: bool = True
    auth_rate_limit_per_minute: int = 10

    # Email. With no SMTP host, development prints messages to the log.
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    mail_from: EmailStr = "no-reply@example.com"
    public_app_url: str = "http://localhost:8000"

    cors_origins: str = "http://localhost:5173"
    static_dir: str | None = None

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def frontend_dist(self) -> Path:
        if self.static_dir:
            return Path(self.static_dir)
        return Path(__file__).resolve().parents[2] / "frontend" / "dist"

    @model_validator(mode="after")
    def refuse_insecure_production_defaults(self) -> "Settings":
        if not self.is_production:
            return self
        if self.jwt_secret == "dev-only-change-me" or len(self.jwt_secret) < 32:
            raise ValueError(
                "Set a JWT_SECRET of at least 32 characters before running in production."
            )
        if self.admin_password == "change-me-now" or len(self.admin_password) < 12:
            raise ValueError(
                "Set an ADMIN_PASSWORD of at least 12 characters before running in production."
            )
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
