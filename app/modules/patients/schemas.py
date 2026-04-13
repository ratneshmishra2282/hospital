from datetime import date

from pydantic import BaseModel, Field


class PatientCreateRequest(BaseModel):
    mrn: str
    facility_id: str | None = None
    full_name: str
    dob: date | None = None
    gender: str | None = None
    phone: str
    alternate_phone: str | None = None
    address: str | None = None
    emergency_contact: dict = Field(default_factory=dict)
    blood_group: str | None = None
    allergies: list[str] = Field(default_factory=list)
    chronic_conditions: list[str] = Field(default_factory=list)
    consent_flags: dict = Field(default_factory=dict)


class PatientUpdateRequest(BaseModel):
    facility_id: str | None = None
    full_name: str | None = None
    dob: date | None = None
    gender: str | None = None
    phone: str | None = None
    alternate_phone: str | None = None
    address: str | None = None
    emergency_contact: dict | None = None
    blood_group: str | None = None
    allergies: list[str] | None = None
    chronic_conditions: list[str] | None = None
    consent_flags: dict | None = None
    status: str | None = None
