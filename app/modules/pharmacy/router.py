import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_tenant_scope, require_permissions
from app.common.error_codes import ErrorCodes
from app.common.pagination import build_pagination_meta
from app.common.responses import list_response, ok_response
from app.core.database import get_db_session
from app.core.exceptions import AppException
from app.modules.pharmacy.models import DispenseItem, DispenseRecord, Medicine, MedicineBatch, StockMovement
from app.modules.pharmacy.schemas import DispenseRequest, MedicineCreateRequest, StockInRequest
from app.modules.users.models import UserMembership

router = APIRouter(prefix="/pharmacy")


@router.post("/medicines", dependencies=[Depends(require_permissions("settings.config.manage"))])
async def create_medicine(
    payload: MedicineCreateRequest,
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    existing = (
        await db.execute(
            select(Medicine.id).where(
                Medicine.tenant_id == membership.tenant_id,
                Medicine.name == payload.name,
            )
        )
    ).scalar_one_or_none()
    if existing:
        raise AppException(ErrorCodes.VALIDATION_ERROR, "Medicine already exists", 409)

    medicine = Medicine(
        tenant_id=membership.tenant_id,
        name=payload.name,
        generic_name=payload.generic_name,
        unit=payload.unit,
        reorder_threshold=payload.reorder_threshold,
        created_by=str(membership.user_id),
        updated_by=str(membership.user_id),
    )
    db.add(medicine)
    await db.commit()
    return ok_response({"medicine_id": str(medicine.id), "name": medicine.name})


@router.get("/medicines")
async def list_medicines(
    search: str | None = Query(default=None),
    sort_by: str = Query(default="name"),
    sort_order: str = Query(default="asc", pattern="^(asc|desc)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    rows = list((await db.execute(select(Medicine).where(Medicine.tenant_id == membership.tenant_id))).scalars())
    if search:
        needle = search.lower()
        rows = [r for r in rows if needle in r.name.lower() or needle in (r.generic_name or "").lower()]
    reverse = sort_order == "desc"
    if sort_by == "unit":
        rows = sorted(rows, key=lambda r: r.unit.lower(), reverse=reverse)
    else:
        rows = sorted(rows, key=lambda r: r.name.lower(), reverse=reverse)
    total = len(rows)
    offset = (page - 1) * page_size
    medicines = rows[offset : offset + page_size]
    return list_response(
        [{"id": str(item.id), "name": item.name, "unit": item.unit} for item in medicines],
        pagination=build_pagination_meta(page=page, page_size=page_size, total=total),
    )


@router.post("/stock-in", dependencies=[Depends(require_permissions("pharmacy.manage"))])
async def stock_in(
    payload: StockInRequest,
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    batch = (
        await db.execute(
            select(MedicineBatch).where(
                MedicineBatch.tenant_id == membership.tenant_id,
                MedicineBatch.medicine_id == uuid.UUID(payload.medicine_id),
                MedicineBatch.batch_number == payload.batch_number,
            )
        )
    ).scalar_one_or_none()
    if not batch:
        batch = MedicineBatch(
            tenant_id=membership.tenant_id,
            facility_id=uuid.UUID(payload.facility_id),
            medicine_id=uuid.UUID(payload.medicine_id),
            batch_number=payload.batch_number,
            expiry_date=date.fromisoformat(payload.expiry_date),
            quantity_on_hand=0,
            purchase_price=payload.purchase_price,
            created_by=str(membership.user_id),
            updated_by=str(membership.user_id),
        )
        db.add(batch)
        await db.flush()

    batch.quantity_on_hand += payload.quantity
    batch.updated_by = str(membership.user_id)
    db.add(
        StockMovement(
            tenant_id=membership.tenant_id,
            medicine_batch_id=batch.id,
            movement_type="stock_in",
            quantity=payload.quantity,
            reason="manual stock in",
            created_by=str(membership.user_id),
            updated_by=str(membership.user_id),
        )
    )
    await db.commit()
    return ok_response({"batch_id": str(batch.id), "quantity_on_hand": batch.quantity_on_hand})


@router.post("/dispense", dependencies=[Depends(require_permissions("pharmacy.manage"))])
async def dispense(
    payload: DispenseRequest,
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    batch = await db.get(MedicineBatch, uuid.UUID(payload.medicine_batch_id))
    if not batch or batch.tenant_id != membership.tenant_id:
        raise AppException(ErrorCodes.RESOURCE_NOT_FOUND, "Batch not found", 404)
    if payload.quantity <= 0 or payload.quantity > batch.quantity_on_hand:
        raise AppException(ErrorCodes.STOCK_UNAVAILABLE, "Insufficient stock for dispense", 409)

    batch.quantity_on_hand -= payload.quantity
    batch.updated_by = str(membership.user_id)
    record = DispenseRecord(
        tenant_id=membership.tenant_id,
        patient_id=uuid.UUID(payload.patient_id),
        prescription_id=uuid.UUID(payload.prescription_id) if payload.prescription_id else None,
        created_by=str(membership.user_id),
        updated_by=str(membership.user_id),
    )
    db.add(record)
    await db.flush()
    db.add(
        DispenseItem(
            tenant_id=membership.tenant_id,
            dispense_record_id=record.id,
            medicine_batch_id=batch.id,
            quantity=payload.quantity,
        )
    )
    db.add(
        StockMovement(
            tenant_id=membership.tenant_id,
            medicine_batch_id=batch.id,
            movement_type="stock_out",
            quantity=payload.quantity,
            reason="dispense",
            created_by=str(membership.user_id),
            updated_by=str(membership.user_id),
        )
    )
    await db.commit()
    return ok_response({"dispense_record_id": str(record.id), "remaining_stock": batch.quantity_on_hand})


@router.get("/stock/alerts")
async def stock_alerts(
    search: str | None = Query(default=None),
    sort_by: str = Query(default="quantity"),
    sort_order: str = Query(default="asc", pattern="^(asc|desc)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    medicines = (await db.execute(select(Medicine).where(Medicine.tenant_id == membership.tenant_id))).scalars()
    result = []
    for med in medicines:
        total = (
            await db.execute(
                select(MedicineBatch.quantity_on_hand).where(
                    MedicineBatch.tenant_id == membership.tenant_id,
                    MedicineBatch.medicine_id == med.id,
                )
            )
        ).scalars().all()
        qty = sum(total)
        if qty <= med.reorder_threshold:
            result.append({"medicine_id": str(med.id), "name": med.name, "quantity": qty})
    if search:
        needle = search.lower()
        result = [r for r in result if needle in r["name"].lower()]
    reverse = sort_order == "desc"
    if sort_by == "name":
        result = sorted(result, key=lambda r: r["name"].lower(), reverse=reverse)
    else:
        result = sorted(result, key=lambda r: r["quantity"], reverse=reverse)
    total = len(result)
    offset = (page - 1) * page_size
    items = result[offset : offset + page_size]
    return list_response(
        items,
        pagination=build_pagination_meta(page=page, page_size=page_size, total=total),
    )
