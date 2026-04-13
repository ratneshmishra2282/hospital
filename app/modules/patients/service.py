import uuid

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.patients.models import Patient


async def find_possible_duplicate_patients(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    full_name: str,
    phone: str,
    limit: int = 5,
) -> list[Patient]:
    query = (
        select(Patient)
        .where(
            Patient.tenant_id == tenant_id,
            or_(Patient.phone == phone, Patient.full_name.ilike(full_name)),
        )
        .limit(limit)
    )
    return list((await db.execute(query)).scalars())
