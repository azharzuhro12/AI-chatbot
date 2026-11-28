from typing import Any, Dict, Optional
from sqlalchemy.orm import Session
from app.models.entities import AuditLog


def record_audit_log(
    db: Session,
    actor_email: str,
    action: str,
    resource_type: str,
    organization_id: Optional[str] = None,
    user_id: Optional[str] = None,
    resource_id: Optional[str] = None,
    ip_address: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None,
) -> AuditLog:
    sanitized_details = {}
    if details:
        for k, v in details.items():
            if any(secret_kw in k.lower() for secret_kw in ("password", "token", "secret", "key")):
                continue
            sanitized_details[k] = v

    entry = AuditLog(
        organization_id=organization_id,
        user_id=user_id,
        actor_email=actor_email,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id else None,
        ip_address=ip_address,
        details_json=sanitized_details,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry

