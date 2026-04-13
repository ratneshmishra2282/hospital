from pydantic import BaseModel


class LabTestCreateRequest(BaseModel):
    code: str
    name: str
    sample_type: str | None = None
    price: float


class LabOrderCreateRequest(BaseModel):
    patient_id: str
    encounter_id: str | None = None
    lab_test_ids: list[str]


class LabStatusRequest(BaseModel):
    status: str


class LabResultEntryRequest(BaseModel):
    result_text: str


class LabReportUploadRequest(BaseModel):
    file_url: str
