from datetime import date

from pydantic import BaseModel, Field


class EncounterVitalInput(BaseModel):
    pulse: int | None = None
    systolic_bp: int | None = None
    diastolic_bp: int | None = None
    temperature_c: float | None = None
    spo2: int | None = None
    respiratory_rate: int | None = None
    notes: str | None = None


class PrescriptionItemInput(BaseModel):
    medicine_name: str
    dosage: str
    frequency: str
    duration_days: int
    instructions: str | None = None


class EncounterCreateRequest(BaseModel):
    facility_id: str
    department_id: str | None = None
    patient_id: str
    doctor_user_id: str
    appointment_id: str | None = None
    encounter_date: date
    chief_complaint: str | None = None
    clinical_notes: str | None = None
    diagnosis_text: str
    follow_up_date: date | None = None
    vitals: EncounterVitalInput | None = None
    prescription_items: list[PrescriptionItemInput] = Field(default_factory=list)
    prescription_notes: str | None = None
    ordered_lab_tests: list[str] = Field(default_factory=list)


class EncounterUpdateRequest(BaseModel):
    chief_complaint: str | None = None
    clinical_notes: str | None = None
    diagnosis_text: str | None = None
    follow_up_date: date | None = None
    status: str | None = None
