from pydantic import BaseModel


class WardCreateRequest(BaseModel):
    facility_id: str
    name: str
    ward_type: str | None = None


class RoomCreateRequest(BaseModel):
    facility_id: str
    ward_id: str
    room_number: str
    floor: int | None = None


class BedCreateRequest(BaseModel):
    facility_id: str
    ward_id: str
    room_id: str
    bed_number: str


class AdmitPatientRequest(BaseModel):
    facility_id: str
    department_id: str | None = None
    patient_id: str
    attending_doctor_user_id: str | None = None
    bed_id: str


class TransferBedRequest(BaseModel):
    new_bed_id: str
    reason: str | None = None


class DischargeRequest(BaseModel):
    summary_text: str
