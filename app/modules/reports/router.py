from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_tenant_scope, require_permissions
from app.common.pagination import build_pagination_meta
from app.common.responses import list_response, ok_response
from app.core.database import get_db_session
from app.modules.admissions.models import Admission, BedAssignment
from app.modules.appointments.models import Appointment
from app.modules.billing.models import Invoice
from app.modules.pharmacy.models import Medicine, MedicineBatch
from app.modules.users.models import UserMembership

router = APIRouter(prefix="/reports")


@router.get("/dashboard", dependencies=[Depends(require_permissions("report.view"))])
async def dashboard(
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    tenant_id = membership.tenant_id
    appointments = (
        await db.execute(select(func.count()).select_from(Appointment).where(Appointment.tenant_id == tenant_id))
    ).scalar_one()
    admissions = (
        await db.execute(select(func.count()).select_from(Admission).where(Admission.tenant_id == tenant_id))
    ).scalar_one()
    pending_invoices = (
        await db.execute(
            select(func.count()).select_from(Invoice).where(
                Invoice.tenant_id == tenant_id, Invoice.status.in_(["pending", "partially_paid"])
            )
        )
    ).scalar_one()
    return ok_response(
        {
            "appointments_total": appointments,
            "admissions_total": admissions,
            "pending_invoices_total": pending_invoices,
        }
    )


@router.get("/bed-occupancy", dependencies=[Depends(require_permissions("report.view"))])
async def bed_occupancy(
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    active = (
        await db.execute(
            select(func.count()).select_from(BedAssignment).where(
                BedAssignment.tenant_id == membership.tenant_id,
                BedAssignment.status == "active",
            )
        )
    ).scalar_one()
    return ok_response({"active_bed_assignments": active})


@router.get("/low-stock", dependencies=[Depends(require_permissions("report.view"))])
async def low_stock_report(
    search: str | None = Query(default=None),
    sort_by: str = Query(default="quantity"),
    sort_order: str = Query(default="asc", pattern="^(asc|desc)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    meds = (await db.execute(select(Medicine).where(Medicine.tenant_id == membership.tenant_id))).scalars()
    output = []
    for med in meds:
        qty = sum(
            (
                await db.execute(
                    select(MedicineBatch.quantity_on_hand).where(
                        MedicineBatch.tenant_id == membership.tenant_id,
                        MedicineBatch.medicine_id == med.id,
                    )
                )
            ).scalars().all()
        )
        if qty <= med.reorder_threshold:
            output.append({"medicine": med.name, "quantity": qty, "threshold": med.reorder_threshold})
    if search:
        needle = search.lower()
        output = [r for r in output if needle in r["medicine"].lower()]
    reverse = sort_order == "desc"
    if sort_by == "medicine":
        output = sorted(output, key=lambda r: r["medicine"].lower(), reverse=reverse)
    else:
        output = sorted(output, key=lambda r: r["quantity"], reverse=reverse)
    total = len(output)
    offset = (page - 1) * page_size
    items = output[offset : offset + page_size]
    return list_response(
        items,
        pagination=build_pagination_meta(page=page, page_size=page_size, total=total),
    )
