from pydantic import BaseModel


class MedicineCreateRequest(BaseModel):
    name: str
    generic_name: str | None = None
    unit: str
    reorder_threshold: int = 0


class StockInRequest(BaseModel):
    facility_id: str
    medicine_id: str
    batch_number: str
    expiry_date: str
    quantity: int
    purchase_price: float | None = None


class DispenseRequest(BaseModel):
    patient_id: str
    prescription_id: str | None = None
    medicine_batch_id: str
    quantity: int
