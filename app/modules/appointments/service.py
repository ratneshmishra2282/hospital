import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.enums import AppointmentStatus
from app.common.error_codes import ErrorCodes
from app.core.exceptions import AppException
from app.modules.appointments.models import Appointment, AppointmentHistory, DoctorSchedule

APPOINTMENT_TRANSITIONS = {
    AppointmentStatus.SCHEDULED.value: {
        AppointmentStatus.CONFIRMED.value,
        AppointmentStatus.CANCELLED.value,
        AppointmentStatus.ARRIVED.value,
        AppointmentStatus.NO_SHOW.value,
    },
    AppointmentStatus.CONFIRMED.value: {
        AppointmentStatus.ARRIVED.value,
        AppointmentStatus.CANCELLED.value,
        AppointmentStatus.NO_SHOW.value,
    },
    AppointmentStatus.ARRIVED.value: {
        AppointmentStatus.IN_CONSULTATION.value,
        AppointmentStatus.CANCELLED.value,
    },
    AppointmentStatus.IN_CONSULTATION.value: {AppointmentStatus.COMPLETED.value},
    AppointmentStatus.COMPLETED.value: set(),
    AppointmentStatus.CANCELLED.value: set(),
    AppointmentStatus.NO_SHOW.value: set(),
}


async def ensure_slot_available(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    doctor_user_id: uuid.UUID,
    appointment_date,
    start_time,
    end_time,
    exclude_appointment_id: uuid.UUID | None = None,
) -> None:
    overlap_query = select(Appointment.id).where(
        Appointment.tenant_id == tenant_id,
        Appointment.doctor_user_id == doctor_user_id,
        Appointment.appointment_date == appointment_date,
        Appointment.status.in_(
            [
                AppointmentStatus.SCHEDULED.value,
                AppointmentStatus.CONFIRMED.value,
                AppointmentStatus.ARRIVED.value,
                AppointmentStatus.IN_CONSULTATION.value,
            ]
        ),
        Appointment.start_time < end_time,
        Appointment.end_time > start_time,
    )
    if exclude_appointment_id:
        overlap_query = overlap_query.where(Appointment.id != exclude_appointment_id)
    overlap = (await db.execute(overlap_query)).scalar_one_or_none()
    if overlap:
        raise AppException(
            ErrorCodes.APPOINTMENT_SLOT_UNAVAILABLE,
            "Selected appointment slot is unavailable",
            409,
        )


async def ensure_within_schedule(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    doctor_user_id: uuid.UUID,
    facility_id: uuid.UUID,
    appointment_date,
    start_time,
    end_time,
) -> None:
    schedule = (
        await db.execute(
            select(DoctorSchedule.id).where(
                DoctorSchedule.tenant_id == tenant_id,
                DoctorSchedule.doctor_user_id == doctor_user_id,
                DoctorSchedule.facility_id == facility_id,
                DoctorSchedule.schedule_date == appointment_date,
                DoctorSchedule.start_time <= start_time,
                DoctorSchedule.end_time >= end_time,
                DoctorSchedule.status == "active",
            )
        )
    ).scalar_one_or_none()
    if not schedule:
        raise AppException(
            ErrorCodes.OUTSIDE_DOCTOR_AVAILABILITY,
            "Slot is outside doctor availability",
            422,
        )


async def next_queue_token(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    facility_id: uuid.UUID,
    appointment_date,
) -> int:
    max_token = (
        await db.execute(
            select(func.max(Appointment.queue_token)).where(
                Appointment.tenant_id == tenant_id,
                Appointment.facility_id == facility_id,
                Appointment.appointment_date == appointment_date,
            )
        )
    ).scalar_one_or_none()
    return int(max_token or 0) + 1


async def record_history(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    appointment_id: uuid.UUID,
    from_status: str | None,
    to_status: str,
    reason: str | None = None,
    payload: dict | None = None,
) -> None:
    db.add(
        AppointmentHistory(
            tenant_id=tenant_id,
            appointment_id=appointment_id,
            from_status=from_status,
            to_status=to_status,
            change_reason=reason,
            payload_json=payload or {},
        )
    )


def validate_transition(from_status: str, to_status: str) -> None:
    allowed = APPOINTMENT_TRANSITIONS.get(from_status, set())
    if to_status not in allowed:
        raise AppException(
            ErrorCodes.INVALID_APPOINTMENT_TRANSITION,
            f"Cannot move appointment from {from_status} to {to_status}",
            409,
        )


def compute_reminder_time(appointment_date, start_time):
    scheduled = datetime.combine(appointment_date, start_time).replace(tzinfo=UTC)
    return scheduled
