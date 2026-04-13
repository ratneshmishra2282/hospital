import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_tenant_scope, require_permissions
from app.common.enums import AdmissionStatus
from app.common.error_codes import ErrorCodes
from app.common.pagination import build_pagination_meta
from app.common.responses import list_response, ok_response
from app.core.database import get_db_session
from app.core.exceptions import AppException
from app.modules.admissions.models import Admission, Bed, BedAssignment, DischargeSummary, Room, Ward
from app.modules.admissions.schemas import (
    AdmitPatientRequest,
    BedCreateRequest,
    DischargeRequest,
    RoomCreateRequest,
    TransferBedRequest,
    WardCreateRequest,
)
from app.modules.users.models import UserMembership

router = APIRouter()


@router.post("/wards", dependencies=[Depends(require_permissions("settings.config.manage"))])
async def create_ward(
    payload: WardCreateRequest,
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    existing = (
        await db.execute(
            select(Ward.id).where(
                Ward.tenant_id == membership.tenant_id,
                Ward.facility_id == uuid.UUID(payload.facility_id),
                Ward.name == payload.name,
            )
        )
    ).scalar_one_or_none()
    if existing:
        raise AppException(ErrorCodes.VALIDATION_ERROR, "Ward with this name already exists", 409)

    ward = Ward(
        tenant_id=membership.tenant_id,
        facility_id=uuid.UUID(payload.facility_id),
        name=payload.name,
        ward_type=payload.ward_type,
        created_by=str(membership.user_id),
        updated_by=str(membership.user_id),
    )
    db.add(ward)
    await db.commit()
    return ok_response({"ward_id": str(ward.id), "name": ward.name})


@router.post("/rooms", dependencies=[Depends(require_permissions("settings.config.manage"))])
async def create_room(
    payload: RoomCreateRequest,
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    existing = (
        await db.execute(
            select(Room.id).where(
                Room.ward_id == uuid.UUID(payload.ward_id),
                Room.room_number == payload.room_number,
            )
        )
    ).scalar_one_or_none()
    if existing:
        raise AppException(ErrorCodes.VALIDATION_ERROR, "Room with this number already exists in ward", 409)

    room = Room(
        tenant_id=membership.tenant_id,
        facility_id=uuid.UUID(payload.facility_id),
        ward_id=uuid.UUID(payload.ward_id),
        room_number=payload.room_number,
        floor=payload.floor,
        created_by=str(membership.user_id),
        updated_by=str(membership.user_id),
    )
    db.add(room)
    await db.commit()
    return ok_response({"room_id": str(room.id), "room_number": room.room_number})


@router.post("/beds", dependencies=[Depends(require_permissions("settings.config.manage"))])
async def create_bed(
    payload: BedCreateRequest,
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    existing = (
        await db.execute(
            select(Bed.id).where(Bed.room_id == uuid.UUID(payload.room_id), Bed.bed_number == payload.bed_number)
        )
    ).scalar_one_or_none()
    if existing:
        raise AppException(ErrorCodes.VALIDATION_ERROR, "Bed with this number already exists in room", 409)

    bed = Bed(
        tenant_id=membership.tenant_id,
        facility_id=uuid.UUID(payload.facility_id),
        ward_id=uuid.UUID(payload.ward_id),
        room_id=uuid.UUID(payload.room_id),
        bed_number=payload.bed_number,
        created_by=str(membership.user_id),
        updated_by=str(membership.user_id),
    )
    db.add(bed)
    await db.commit()
    return ok_response({"bed_id": str(bed.id), "bed_number": bed.bed_number})


@router.get("/wards")
async def list_wards(
    search: str | None = Query(default=None),
    sort_by: str = Query(default="name"),
    sort_order: str = Query(default="asc", pattern="^(asc|desc)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    rows = list((await db.execute(select(Ward).where(Ward.tenant_id == membership.tenant_id))).scalars())
    if search:
        needle = search.lower()
        rows = [r for r in rows if needle in r.name.lower()]
    reverse = sort_order == "desc"
    if sort_by == "name":
        rows = sorted(rows, key=lambda r: r.name.lower(), reverse=reverse)
    total = len(rows)
    offset = (page - 1) * page_size
    wards = rows[offset : offset + page_size]
    return list_response(
        [{"id": str(item.id), "name": item.name} for item in wards],
        pagination=build_pagination_meta(page=page, page_size=page_size, total=total),
    )


@router.get("/rooms/{ward_id}")
async def list_rooms(
    ward_id: str,
    search: str | None = Query(default=None),
    sort_by: str = Query(default="room_number"),
    sort_order: str = Query(default="asc", pattern="^(asc|desc)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    rows = list(
        await db.execute(
            select(Room).where(
                Room.tenant_id == membership.tenant_id,
                Room.ward_id == uuid.UUID(ward_id),
            )
        )
    ).scalars()
    if search:
        needle = search.lower()
        rows = [r for r in rows if needle in r.room_number.lower()]
    reverse = sort_order == "desc"
    if sort_by == "floor":
        rows = sorted(rows, key=lambda r: (r.floor if r.floor is not None else -1), reverse=reverse)
    else:
        rows = sorted(rows, key=lambda r: r.room_number.lower(), reverse=reverse)
    total = len(rows)
    offset = (page - 1) * page_size
    rooms = rows[offset : offset + page_size]
    return list_response(
        [{"id": str(item.id), "room_number": item.room_number, "floor": item.floor} for item in rooms],
        pagination=build_pagination_meta(page=page, page_size=page_size, total=total),
    )


@router.get("/beds/{room_id}")
async def list_beds(
    room_id: str,
    search: str | None = Query(default=None),
    sort_by: str = Query(default="bed_number"),
    sort_order: str = Query(default="asc", pattern="^(asc|desc)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    rows = list(
        await db.execute(
            select(Bed).where(
                Bed.tenant_id == membership.tenant_id,
                Bed.room_id == uuid.UUID(room_id),
            )
        )
    ).scalars()
    if search:
        needle = search.lower()
        rows = [r for r in rows if needle in r.bed_number.lower()]
    reverse = sort_order == "desc"
    if sort_by == "is_active":
        rows = sorted(rows, key=lambda r: r.is_active, reverse=reverse)
    else:
        rows = sorted(rows, key=lambda r: r.bed_number.lower(), reverse=reverse)
    total = len(rows)
    offset = (page - 1) * page_size
    beds = rows[offset : offset + page_size]
    return list_response(
        [{"id": str(item.id), "bed_number": item.bed_number, "is_active": item.is_active} for item in beds],
        pagination=build_pagination_meta(page=page, page_size=page_size, total=total),
    )


@router.post("/admissions", dependencies=[Depends(require_permissions("admission.manage"))])
async def admit_patient(
    payload: AdmitPatientRequest,
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    active_bed = (
        await db.execute(
            select(BedAssignment.id).where(
                BedAssignment.tenant_id == membership.tenant_id,
                BedAssignment.bed_id == uuid.UUID(payload.bed_id),
                BedAssignment.status == "active",
            )
        )
    ).scalar_one_or_none()
    if active_bed:
        raise AppException(ErrorCodes.BED_UNAVAILABLE, "Selected bed is already assigned", 409)

    admission = Admission(
        tenant_id=membership.tenant_id,
        facility_id=uuid.UUID(payload.facility_id),
        department_id=uuid.UUID(payload.department_id) if payload.department_id else None,
        patient_id=uuid.UUID(payload.patient_id),
        attending_doctor_user_id=(
            uuid.UUID(payload.attending_doctor_user_id) if payload.attending_doctor_user_id else None
        ),
        admitted_at=datetime.now(UTC),
        created_by=str(membership.user_id),
        updated_by=str(membership.user_id),
    )
    db.add(admission)
    await db.flush()
    db.add(
        BedAssignment(
            tenant_id=membership.tenant_id,
            admission_id=admission.id,
            bed_id=uuid.UUID(payload.bed_id),
            assigned_at=datetime.now(UTC),
            created_by=str(membership.user_id),
            updated_by=str(membership.user_id),
        )
    )
    await db.commit()
    return ok_response({"admission_id": str(admission.id), "status": admission.status})


@router.patch("/admissions/{admission_id}/transfer", dependencies=[Depends(require_permissions("admission.manage"))])
async def transfer_bed(
    admission_id: str,
    payload: TransferBedRequest,
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    active_assignment = (
        await db.execute(
            select(BedAssignment).where(
                BedAssignment.tenant_id == membership.tenant_id,
                BedAssignment.admission_id == uuid.UUID(admission_id),
                BedAssignment.status == "active",
            )
        )
    ).scalar_one_or_none()
    if not active_assignment:
        raise AppException(ErrorCodes.RESOURCE_NOT_FOUND, "Active bed assignment not found", 404)

    collision = (
        await db.execute(
            select(BedAssignment.id).where(
                BedAssignment.tenant_id == membership.tenant_id,
                BedAssignment.bed_id == uuid.UUID(payload.new_bed_id),
                BedAssignment.status == "active",
            )
        )
    ).scalar_one_or_none()
    if collision:
        raise AppException(ErrorCodes.BED_UNAVAILABLE, "Target bed is already assigned", 409)

    active_assignment.status = "released"
    active_assignment.released_at = datetime.now(UTC)
    active_assignment.updated_by = str(membership.user_id)
    db.add(
        BedAssignment(
            tenant_id=membership.tenant_id,
            admission_id=uuid.UUID(admission_id),
            bed_id=uuid.UUID(payload.new_bed_id),
            assigned_at=datetime.now(UTC),
            created_by=str(membership.user_id),
            updated_by=str(membership.user_id),
        )
    )
    admission = await db.get(Admission, uuid.UUID(admission_id))
    if admission:
        admission.status = AdmissionStatus.TRANSFERRED.value
        admission.updated_by = str(membership.user_id)
    await db.commit()
    return ok_response({"admission_id": admission_id, "status": AdmissionStatus.TRANSFERRED.value})


@router.patch("/admissions/{admission_id}/discharge", dependencies=[Depends(require_permissions("admission.manage"))])
async def discharge_patient(
    admission_id: str,
    payload: DischargeRequest,
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    admission = (
        await db.execute(
            select(Admission).where(
                Admission.id == uuid.UUID(admission_id),
                Admission.tenant_id == membership.tenant_id,
            )
        )
    ).scalar_one_or_none()
    if not admission:
        raise AppException(ErrorCodes.RESOURCE_NOT_FOUND, "Admission not found", 404)

    admission.status = AdmissionStatus.DISCHARGED.value
    admission.discharged_at = datetime.now(UTC)
    admission.updated_by = str(membership.user_id)
    active_assignments = (
        await db.execute(
            select(BedAssignment).where(
                BedAssignment.tenant_id == membership.tenant_id,
                BedAssignment.admission_id == admission.id,
                BedAssignment.status == "active",
            )
        )
    ).scalars()
    for assignment in active_assignments:
        assignment.status = "released"
        assignment.released_at = datetime.now(UTC)
        assignment.updated_by = str(membership.user_id)

    db.add(
        DischargeSummary(
            tenant_id=membership.tenant_id,
            admission_id=admission.id,
            summary_text=payload.summary_text,
            created_by=str(membership.user_id),
            updated_by=str(membership.user_id),
        )
    )
    await db.commit()
    return ok_response({"admission_id": str(admission.id), "status": admission.status})


@router.get("/admissions/current")
async def list_current_admissions(
    search: str | None = Query(default=None),
    sort_by: str = Query(default="status"),
    sort_order: str = Query(default="asc", pattern="^(asc|desc)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    rows = list(
        await db.execute(
            select(Admission).where(
                Admission.tenant_id == membership.tenant_id,
                Admission.status.in_([AdmissionStatus.ADMITTED.value, AdmissionStatus.TRANSFERRED.value]),
            )
        )
    ).scalars()
    if search:
        needle = search.lower()
        rows = [r for r in rows if needle in str(r.patient_id) or needle in r.status.lower()]
    reverse = sort_order == "desc"
    if sort_by == "patient_id":
        rows = sorted(rows, key=lambda r: str(r.patient_id), reverse=reverse)
    else:
        rows = sorted(rows, key=lambda r: r.status.lower(), reverse=reverse)
    total = len(rows)
    offset = (page - 1) * page_size
    admissions = rows[offset : offset + page_size]
    return list_response(
        [{"id": str(item.id), "patient_id": str(item.patient_id), "status": item.status} for item in admissions],
        pagination=build_pagination_meta(page=page, page_size=page_size, total=total),
    )
