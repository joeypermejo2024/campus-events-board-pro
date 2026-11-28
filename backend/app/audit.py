import uuid
from typing import Any

from sqlalchemy.orm import Session

from .models import AuditLog
from .observability import current_request_id


def record_audit(
    db: Session,
    *,
    actor_id: uuid.UUID | None,
    action: str,
    entity_type: str,
    entity_id: str | uuid.UUID,
    details: dict[str, Any] | None = None,
) -> None:
    """Queue an audit row; the caller commits it with the change it describes."""
    db.add(
        AuditLog(
            actor_id=actor_id,
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id),
            details=details or {},
            request_id=current_request_id(),
        )
    )
