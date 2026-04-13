from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.models import AuditLog


async def create_audit_log(
    db: AsyncSession,
    action: str,
    entity_type: str,
    entity_id: str,
    metadata: dict,
    tenant_id=None,
    actor_user_id=None,
) -> None:
    db.add(
        AuditLog(
            tenant_id=tenant_id,
            actor_user_id=actor_user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            metadata_json=metadata,
        )
    )
