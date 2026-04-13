from pydantic import BaseModel


class TenantCreateRequest(BaseModel):
    name: str


class FacilityCreateRequest(BaseModel):
    name: str
    code: str | None = None


class DepartmentCreateRequest(BaseModel):
    name: str


class TenantSettingsUpdateRequest(BaseModel):
    timezone: str | None = None
    currency: str | None = None
    invoice_prefix: str | None = None
    mrn_prefix: str | None = None
