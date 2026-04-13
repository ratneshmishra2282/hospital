import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_tenant_scope, require_permissions
from app.common.enums import LabOrderStatus
from app.common.error_codes import ErrorCodes
from app.common.pagination import build_pagination_meta
from app.common.responses import list_response, ok_response
from app.core.database import get_db_session
from app.core.exceptions import AppException
from app.modules.lab.models import LabOrder, LabOrderItem, LabReportFile, LabResult, LabTest
from app.modules.lab.schemas import (
    LabOrderCreateRequest,
    LabReportUploadRequest,
    LabResultEntryRequest,
    LabStatusRequest,
    LabTestCreateRequest,
)
from app.modules.users.models import UserMembership

router = APIRouter(prefix="/lab")


@router.post("/tests", dependencies=[Depends(require_permissions("settings.config.manage"))])
async def create_lab_test(
    payload: LabTestCreateRequest,
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    existing = (
        await db.execute(
            select(LabTest.id).where(
                LabTest.tenant_id == membership.tenant_id,
                LabTest.code == payload.code,
            )
        )
    ).scalar_one_or_none()
    if existing:
        raise AppException(ErrorCodes.VALIDATION_ERROR, "Lab test code already exists", 409)

    test = LabTest(
        tenant_id=membership.tenant_id,
        code=payload.code,
        name=payload.name,
        sample_type=payload.sample_type,
        price=payload.price,
        created_by=str(membership.user_id),
        updated_by=str(membership.user_id),
    )
    db.add(test)
    await db.commit()
    return ok_response({"lab_test_id": str(test.id), "code": test.code, "name": test.name})


@router.get("/tests")
async def list_lab_tests(
    search: str | None = Query(default=None),
    sort_by: str = Query(default="name"),
    sort_order: str = Query(default="asc", pattern="^(asc|desc)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    rows = list((await db.execute(select(LabTest).where(LabTest.tenant_id == membership.tenant_id))).scalars())
    if search:
        needle = search.lower()
        rows = [r for r in rows if needle in r.name.lower() or needle in r.code.lower()]
    reverse = sort_order == "desc"
    if sort_by == "code":
        rows = sorted(rows, key=lambda r: r.code.lower(), reverse=reverse)
    else:
        rows = sorted(rows, key=lambda r: r.name.lower(), reverse=reverse)
    total = len(rows)
    offset = (page - 1) * page_size
    tests = rows[offset : offset + page_size]
    return list_response(
        [{"id": str(item.id), "code": item.code, "name": item.name} for item in tests],
        pagination=build_pagination_meta(page=page, page_size=page_size, total=total),
    )


@router.post("/orders", dependencies=[Depends(require_permissions("lab.manage"))])
async def create_lab_order(
    payload: LabOrderCreateRequest,
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    order = LabOrder(
        tenant_id=membership.tenant_id,
        patient_id=uuid.UUID(payload.patient_id),
        encounter_id=uuid.UUID(payload.encounter_id) if payload.encounter_id else None,
        created_by=str(membership.user_id),
        updated_by=str(membership.user_id),
    )
    db.add(order)
    await db.flush()
    for test_id in payload.lab_test_ids:
        db.add(
            LabOrderItem(
                tenant_id=membership.tenant_id,
                lab_order_id=order.id,
                lab_test_id=uuid.UUID(test_id),
            )
        )
    await db.commit()
    return ok_response({"lab_order_id": str(order.id), "status": order.status})


@router.patch("/orders/{order_id}/status", dependencies=[Depends(require_permissions("lab.manage"))])
async def update_lab_order_status(
    order_id: str,
    payload: LabStatusRequest,
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    order = await db.get(LabOrder, uuid.UUID(order_id))
    if not order or order.tenant_id != membership.tenant_id:
        raise AppException(ErrorCodes.RESOURCE_NOT_FOUND, "Lab order not found", 404)
    valid_statuses = {item.value for item in LabOrderStatus}
    if payload.status not in valid_statuses:
        raise AppException(ErrorCodes.VALIDATION_ERROR, "Invalid lab status", 422)
    order.status = payload.status
    order.updated_by = str(membership.user_id)
    if payload.status == LabOrderStatus.COLLECTED.value:
        order.collected_at = datetime.now(UTC)
    if payload.status == LabOrderStatus.COMPLETED.value:
        order.completed_at = datetime.now(UTC)
    await db.commit()
    return ok_response({"lab_order_id": str(order.id), "status": order.status})


@router.post("/orders/{order_id}/results/{item_id}", dependencies=[Depends(require_permissions("lab.manage"))])
async def enter_result(
    order_id: str,
    item_id: str,
    payload: LabResultEntryRequest,
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    _ = order_id
    result = LabResult(
        tenant_id=membership.tenant_id,
        lab_order_item_id=uuid.UUID(item_id),
        result_text=payload.result_text,
        created_by=str(membership.user_id),
        updated_by=str(membership.user_id),
    )
    db.add(result)
    await db.commit()
    return ok_response({"lab_result_id": str(result.id)})


@router.post("/orders/{order_id}/report", dependencies=[Depends(require_permissions("lab.manage"))])
async def upload_report(
    order_id: str,
    payload: LabReportUploadRequest,
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    report = LabReportFile(
        tenant_id=membership.tenant_id,
        lab_order_id=uuid.UUID(order_id),
        file_url=payload.file_url,
        created_by=str(membership.user_id),
        updated_by=str(membership.user_id),
    )
    db.add(report)
    await db.commit()
    return ok_response({"report_id": str(report.id), "file_url": report.file_url})
