from pydantic import BaseModel


class ServiceCatalogCreateRequest(BaseModel):
    facility_id: str | None = None
    code: str
    name: str
    category: str | None = None
    price: float


class InvoiceLineItemInput(BaseModel):
    description: str
    quantity: int
    unit_price: float


class InvoiceCreateRequest(BaseModel):
    patient_id: str
    line_items: list[InvoiceLineItemInput]


class PaymentRecordRequest(BaseModel):
    amount: float
    method: str


class RefundRequest(BaseModel):
    amount: float
    reason: str | None = None
