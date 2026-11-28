import logging
import smtplib
from email.message import EmailMessage

from .config import settings

logger = logging.getLogger("app.mail")


def send_email(to: str, subject: str, body: str) -> None:
    """Send through SMTP when configured, otherwise print in development.

    Production deliberately does not print reset links, because logs are often
    shipped to third-party services.
    """
    if not settings.smtp_host:
        if settings.is_production:
            logger.error("SMTP is not configured; %s was not sent.", subject)
            return
        logger.info("DEV EMAIL\nTo: %s\nSubject: %s\n\n%s", to, subject, body)
        return

    message = EmailMessage()
    message["From"] = str(settings.mail_from)
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)

    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as server:
        server.starttls()
        if settings.smtp_user:
            server.login(settings.smtp_user, settings.smtp_password)
        server.send_message(message)


def send_password_reset(to: str, token: str) -> None:
    link = f"{settings.public_app_url}/?reset_token={token}"
    send_email(
        to=to,
        subject="Reset your Campus Events password",
        body=(
            "Someone asked to reset your Campus Events password.\n\n"
            f"Open this link within {settings.password_reset_minutes} minutes:\n{link}\n\n"
            "If this was not you, you can ignore this email."
        ),
    )
