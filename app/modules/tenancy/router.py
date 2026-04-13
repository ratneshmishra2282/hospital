import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_tenant_scope, require_permissions
from app.common.error_codes import ErrorCodes
from app.common.pagination import build_pagination_meta
from app.common.responses import list_response, ok_response
from app.core.database import get_db_session
from app.core.exceptions import AppException
from app.modules.tenancy.models import Department, Facility, Tenant, TenantSettings
from app.modules.tenancy.schemas import (
    DepartmentCreateRequest,
    FacilityCreateRequest,
    TenantCreateRequest,
    TenantSettingsUpdateRequest,
)
from app.modules.users.models import UserMembership

router = APIRouter()


@router.post("/tenants")
async def create_tenant(payload: TenantCreateRequest, db: AsyncSession = Depends(get_db_session)):
    tenant = Tenant(name=payload.name)
    db.add(tenant)
    await db.flush()
    db.add(TenantSettings(tenant_id=tenant.id))
    await db.commit()
    return ok_response({"tenant_id": str(tenant.id), "name": tenant.name})


@router.post(
    "/facilities",
    dependencies=[Depends(require_permissions("settings.config.manage", "user.role.manage"))],
)
async def create_facility(
    payload: FacilityCreateRequest,
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    existing = (
        await db.execute(
            select(Facility.id).where(
                Facility.tenant_id == membership.tenant_id,
                Facility.name == payload.name,
            )
        )
    ).scalar_one_or_none()
    if existing:
        raise AppException(ErrorCodes.VALIDATION_ERROR, "Facility with this name already exists", 409)
    facility = Facility(tenant_id=membership.tenant_id, name=payload.name, code=payload.code)
    db.add(facility)
    await db.commit()
    return ok_response({"facility_id": str(facility.id), "name": facility.name})


@router.post(
    "/departments/{facility_id}",
    dependencies=[Depends(require_permissions("settings.config.manage", "user.role.manage"))],
)
async def create_department(
    facility_id: str,
    payload: DepartmentCreateRequest,
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    existing = (
        await db.execute(
            select(Department.id).where(
                Department.facility_id == uuid.UUID(facility_id),
                Department.name == payload.name,
            )
        )
    ).scalar_one_or_none()
    if existing:
        raise AppException(ErrorCodes.VALIDATION_ERROR, "Department with this name already exists", 409)
    department = Department(
        tenant_id=membership.tenant_id,
        facility_id=uuid.UUID(facility_id),
        name=payload.name,
    )
    db.add(department)
    await db.commit()
    return ok_response({"department_id": str(department.id), "name": department.name})


@router.get("/facilities")
async def list_facilities(
    search: str | None = Query(default=None),
    sort_by: str = Query(default="name"),
    sort_order: str = Query(default="asc", pattern="^(asc|desc)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    rows = list((await db.execute(select(Facility).where(Facility.tenant_id == membership.tenant_id))).scalars())
    if search:
        needle = search.lower()
        rows = [r for r in rows if needle in r.name.lower() or (r.code and needle in r.code.lower())]
    reverse = sort_order == "desc"
    if sort_by == "code":
        rows = sorted(rows, key=lambda r: (r.code or "").lower(), reverse=reverse)
    else:
        rows = sorted(rows, key=lambda r: r.name.lower(), reverse=reverse)
    total = len(rows)
    offset = (page - 1) * page_size
    items = rows[offset : offset + page_size]
    return list_response(
        [{"id": str(item.id), "name": item.name, "code": item.code} for item in items],
        pagination=build_pagination_meta(page=page, page_size=page_size, total=total),
    )


@router.get("/departments/{facility_id}")
async def list_departments(
    facility_id: str,
    search: str | None = Query(default=None),
    sort_by: str = Query(default="name"),
    sort_order: str = Query(default="asc", pattern="^(asc|desc)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    rows = list(
        await db.execute(
            select(Department).where(
                Department.tenant_id == membership.tenant_id,
                Department.facility_id == uuid.UUID(facility_id),
            )
        )
    ).scalars()
    if search:
        needle = search.lower()
        rows = [r for r in rows if needle in r.name.lower()]
    reverse = sort_order == "desc"
    if sort_by == "name":
        rows = sorted(rows, key=lambda r: r.name.lower(), reverse=reverse)
    total = len(rows)
    offset = (page - 1) * page_size
    items = rows[offset : offset + page_size]
    return list_response(
        [{"id": str(item.id), "name": item.name} for item in items],
        pagination=build_pagination_meta(page=page, page_size=page_size, total=total),
    )


@router.patch(
    "/tenant-settings",
    dependencies=[Depends(require_permissions("settings.config.manage"))],
)
async def update_tenant_settings(
    payload: TenantSettingsUpdateRequest,
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    settings = (
        await db.execute(select(TenantSettings).where(TenantSettings.tenant_id == membership.tenant_id))
    ).scalar_one_or_none()
    if not settings:
        raise AppException(ErrorCodes.RESOURCE_NOT_FOUND, "Tenant settings were not found", 404)

    for field_name, value in payload.model_dump(exclude_none=True).items():
        setattr(settings, field_name, value)
    settings.updated_by = str(membership.user_id)
    await db.commit()
    return ok_response(
        {
            "tenant_id": str(settings.tenant_id),
            "timezone": settings.timezone,
            "currency": settings.currency,
            "invoice_prefix": settings.invoice_prefix,
            "mrn_prefix": settings.mrn_prefix,
        }
    )


@router.get("/tenant-settings")
async def get_tenant_settings(
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    settings = (
        await db.execute(select(TenantSettings).where(TenantSettings.tenant_id == membership.tenant_id))
    ).scalar_one_or_none()
    if not settings:
        raise AppException(ErrorCodes.RESOURCE_NOT_FOUND, "Tenant settings were not found", 404)
    return ok_response(
        {
            "tenant_id": str(settings.tenant_id),
            "timezone": settings.timezone,
            "currency": settings.currency,
            "invoice_prefix": settings.invoice_prefix,
            "mrn_prefix": settings.mrn_prefix,
            "feature_flags": settings.feature_flags,
        }
    )
