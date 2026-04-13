from datetime import date, time

from pydantic import BaseModel


class DoctorScheduleCreateRequest(BaseModel):
    doctor_user_id: str
    facility_id: str
    department_id: str | None = None
    schedule_date: date
    start_time: time
    end_time: time


class AppointmentCreateRequest(BaseModel):
    facility_id: str
    department_id: str | None = None
    patient_id: str
    doctor_user_id: str
    appointment_date: date
    start_time: time
    end_time: time
    is_walk_in: bool = False


class AppointmentRescheduleRequest(BaseModel):
    appointment_date: date
    start_time: time
    end_time: time
    reason: str | None = None


class AppointmentStatusRequest(BaseModel):
    reason: str | None = None
