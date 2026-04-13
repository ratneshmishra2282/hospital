import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_tenant_scope, require_permissions
from app.common.enums import AppointmentStatus
from app.common.error_codes import ErrorCodes
from app.common.pagination import build_pagination_meta
from app.common.responses import list_response, ok_response
from app.core.database import get_db_session
from app.core.exceptions import AppException
from app.modules.appointments.models import Appointment, DoctorSchedule
from app.modules.appointments.schemas import (
    AppointmentCreateRequest,
    AppointmentRescheduleRequest,
    AppointmentStatusRequest,
    DoctorScheduleCreateRequest,
)
from app.modules.appointments.service import (
    compute_reminder_time,
    ensure_slot_available,
    ensure_within_schedule,
    next_queue_token,
    record_history,
    validate_transition,
)
from app.modules.users.models import UserMembership
from workers.tasks.notifications import send_appointment_reminder

router = APIRouter(prefix="/appointments")


@router.post("/schedules", dependencies=[Depends(require_permissions("settings.config.manage"))])
async def create_doctor_schedule(
    payload: DoctorScheduleCreateRequest,
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    if payload.end_time <= payload.start_time:
        raise AppException(ErrorCodes.VALIDATION_ERROR, "End time must be greater than start time", 422)

    existing = (
        await db.execute(
            select(DoctorSchedule.id).where(
                DoctorSchedule.tenant_id == membership.tenant_id,
                DoctorSchedule.doctor_user_id == uuid.UUID(payload.doctor_user_id),
                DoctorSchedule.facility_id == uuid.UUID(payload.facility_id),
                DoctorSchedule.schedule_date == payload.schedule_date,
                DoctorSchedule.start_time == payload.start_time,
                DoctorSchedule.end_time == payload.end_time,
            )
        )
    ).scalar_one_or_none()
    if existing:
        raise AppException(ErrorCodes.VALIDATION_ERROR, "Same doctor schedule slot already exists", 409)

    schedule = DoctorSchedule(
        tenant_id=membership.tenant_id,
        doctor_user_id=uuid.UUID(payload.doctor_user_id),
        facility_id=uuid.UUID(payload.facility_id),
        department_id=uuid.UUID(payload.department_id) if payload.department_id else None,
        schedule_date=payload.schedule_date,
        start_time=payload.start_time,
        end_time=payload.end_time,
        created_by=str(membership.user_id),
        updated_by=str(membership.user_id),
    )
    db.add(schedule)
    await db.commit()
    return ok_response({"schedule_id": str(schedule.id), "status": schedule.status})


@router.get("/schedules")
async def list_doctor_schedules(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    query = select(DoctorSchedule).where(DoctorSchedule.tenant_id == membership.tenant_id)
    all_rows = list((await db.execute(query.order_by(DoctorSchedule.schedule_date.desc()))).scalars())
    total = len(all_rows)
    offset = (page - 1) * page_size
    items = all_rows[offset : offset + page_size]
    return list_response(
        [
            {
                "id": str(item.id),
                "doctor_user_id": str(item.doctor_user_id),
                "facility_id": str(item.facility_id),
                "department_id": str(item.department_id) if item.department_id else None,
                "schedule_date": str(item.schedule_date),
                "start_time": item.start_time.isoformat(),
                "end_time": item.end_time.isoformat(),
                "status": item.status,
            }
            for item in items
        ],
        pagination=build_pagination_meta(page=page, page_size=page_size, total=total),
    )


@router.post("/", dependencies=[Depends(require_permissions("appointment.manage"))])
async def create_appointment(
    payload: AppointmentCreateRequest,
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    if payload.end_time <= payload.start_time:
        raise AppException(ErrorCodes.VALIDATION_ERROR, "End time must be greater than start time", 422)

    doctor_user_id = uuid.UUID(payload.doctor_user_id)
    facility_id = uuid.UUID(payload.facility_id)
    await ensure_within_schedule(
        db,
        membership.tenant_id,
        doctor_user_id,
        facility_id,
        payload.appointment_date,
        payload.start_time,
        payload.end_time,
    )
    await ensure_slot_available(
        db,
        membership.tenant_id,
        doctor_user_id,
        payload.appointment_date,
        payload.start_time,
        payload.end_time,
    )
    token = await next_queue_token(db, membership.tenant_id, facility_id, payload.appointment_date)
    reminder_time = compute_reminder_time(payload.appointment_date, payload.start_time)

    appointment = Appointment(
        tenant_id=membership.tenant_id,
        facility_id=facility_id,
        department_id=uuid.UUID(payload.department_id) if payload.department_id else None,
        patient_id=uuid.UUID(payload.patient_id),
        doctor_user_id=doctor_user_id,
        appointment_date=payload.appointment_date,
        start_time=payload.start_time,
        end_time=payload.end_time,
        queue_token=token,
        is_walk_in=payload.is_walk_in,
        reminder_scheduled_at=reminder_time,
        created_by=str(membership.user_id),
        updated_by=str(membership.user_id),
    )
    db.add(appointment)
    await db.flush()
    await record_history(db, membership.tenant_id, appointment.id, None, AppointmentStatus.SCHEDULED.value)
    await db.commit()

    send_appointment_reminder.delay(str(appointment.id))
    return ok_response({"appointment_id": str(appointment.id), "status": appointment.status, "queue_token": token})


@router.patch("/{appointment_id}/reschedule", dependencies=[Depends(require_permissions("appointment.manage"))])
async def reschedule_appointment(
    appointment_id: str,
    payload: AppointmentRescheduleRequest,
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    appointment = (
        await db.execute(
            select(Appointment).where(
                Appointment.id == uuid.UUID(appointment_id),
                Appointment.tenant_id == membership.tenant_id,
            )
        )
    ).scalar_one_or_none()
    if not appointment:
        raise AppException(ErrorCodes.RESOURCE_NOT_FOUND, "Appointment not found", 404)

    await ensure_within_schedule(
        db,
        membership.tenant_id,
        appointment.doctor_user_id,
        appointment.facility_id,
        payload.appointment_date,
        payload.start_time,
        payload.end_time,
    )
    await ensure_slot_available(
        db,
        membership.tenant_id,
        appointment.doctor_user_id,
        payload.appointment_date,
        payload.start_time,
        payload.end_time,
        exclude_appointment_id=appointment.id,
    )
    appointment.appointment_date = payload.appointment_date
    appointment.start_time = payload.start_time
    appointment.end_time = payload.end_time
    appointment.reminder_scheduled_at = compute_reminder_time(payload.appointment_date, payload.start_time)
    appointment.updated_by = str(membership.user_id)
    await record_history(
        db,
        membership.tenant_id,
        appointment.id,
        appointment.status,
        appointment.status,
        payload.reason,
        payload={"rescheduled": True},
    )
    await db.commit()
    send_appointment_reminder.delay(str(appointment.id))
    return ok_response({"appointment_id": str(appointment.id), "status": appointment.status})


async def _change_status(
    appointment_id: str,
    target_status: str,
    reason: str | None,
    membership: UserMembership,
    db: AsyncSession,
):
    appointment = (
        await db.execute(
            select(Appointment).where(
                Appointment.id == uuid.UUID(appointment_id),
                Appointment.tenant_id == membership.tenant_id,
            )
        )
    ).scalar_one_or_none()
    if not appointment:
        raise AppException(ErrorCodes.RESOURCE_NOT_FOUND, "Appointment not found", 404)

    previous_status = appointment.status
    validate_transition(previous_status, target_status)
    appointment.status = target_status
    if target_status == AppointmentStatus.CANCELLED.value:
        appointment.cancellation_reason = reason
    appointment.updated_by = str(membership.user_id)
    await record_history(
        db,
        membership.tenant_id,
        appointment.id,
        previous_status,
        target_status,
        reason,
    )
    await db.commit()
    return ok_response({"appointment_id": str(appointment.id), "status": appointment.status})


@router.patch("/{appointment_id}/confirm", dependencies=[Depends(require_permissions("appointment.manage"))])
async def confirm_appointment(
    appointment_id: str,
    payload: AppointmentStatusRequest,
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    return await _change_status(appointment_id, AppointmentStatus.CONFIRMED.value, payload.reason, membership, db)


@router.patch("/{appointment_id}/cancel", dependencies=[Depends(require_permissions("appointment.manage"))])
async def cancel_appointment(
    appointment_id: str,
    payload: AppointmentStatusRequest,
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    return await _change_status(appointment_id, AppointmentStatus.CANCELLED.value, payload.reason, membership, db)


@router.patch("/{appointment_id}/arrive", dependencies=[Depends(require_permissions("appointment.manage"))])
async def arrive_appointment(
    appointment_id: str,
    payload: AppointmentStatusRequest,
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    return await _change_status(appointment_id, AppointmentStatus.ARRIVED.value, payload.reason, membership, db)


@router.patch("/{appointment_id}/no-show", dependencies=[Depends(require_permissions("appointment.manage"))])
async def no_show_appointment(
    appointment_id: str,
    payload: AppointmentStatusRequest,
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    return await _change_status(appointment_id, AppointmentStatus.NO_SHOW.value, payload.reason, membership, db)


@router.get("/daily")
async def list_daily_appointments(
    appointment_date: date = Query(...),
    facility_id: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    query = select(Appointment).where(
        Appointment.tenant_id == membership.tenant_id,
        Appointment.appointment_date == appointment_date,
    )
    if facility_id:
        query = query.where(Appointment.facility_id == uuid.UUID(facility_id))
    all_rows = list((await db.execute(query.order_by(Appointment.start_time.asc()))).scalars())
    total = len(all_rows)
    offset = (page - 1) * page_size
    items = all_rows[offset : offset + page_size]
    return list_response(
        [
            {
                "id": str(item.id),
                "patient_id": str(item.patient_id),
                "doctor_user_id": str(item.doctor_user_id),
                "start_time": item.start_time.isoformat(),
                "end_time": item.end_time.isoformat(),
                "queue_token": item.queue_token,
                "status": item.status,
            }
            for item in items
        ],
        pagination=build_pagination_meta(page=page, page_size=page_size, total=total),
    )
