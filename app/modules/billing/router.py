import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_tenant_scope, require_permissions
from app.common.enums import InvoiceStatus
from app.common.error_codes import ErrorCodes
from app.common.pagination import build_pagination_meta
from app.common.responses import ok_response
from app.core.database import get_db_session
from app.core.exceptions import AppException
from app.modules.billing.models import (
    Invoice,
    InvoiceLineItem,
    Payment,
    Receipt,
    Refund,
    ServiceCatalogItem,
)
from app.modules.billing.schemas import (
    InvoiceCreateRequest,
    PaymentRecordRequest,
    RefundRequest,
    ServiceCatalogCreateRequest,
)
from app.modules.users.models import UserMembership

router = APIRouter()


@router.post("/catalog/services", dependencies=[Depends(require_permissions("settings.config.manage"))])
async def create_service_catalog_item(
    payload: ServiceCatalogCreateRequest,
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    facility_uuid = uuid.UUID(payload.facility_id) if payload.facility_id else None
    existing = (
        await db.execute(
            select(ServiceCatalogItem.id).where(
                ServiceCatalogItem.tenant_id == membership.tenant_id,
                ServiceCatalogItem.facility_id == facility_uuid,
                ServiceCatalogItem.code == payload.code,
            )
        )
    ).scalar_one_or_none()
    if existing:
        raise AppException(ErrorCodes.VALIDATION_ERROR, "Service code already exists", 409)

    item = ServiceCatalogItem(
        tenant_id=membership.tenant_id,
        facility_id=facility_uuid,
        code=payload.code,
        name=payload.name,
        category=payload.category,
        price=payload.price,
        created_by=str(membership.user_id),
        updated_by=str(membership.user_id),
    )
    db.add(item)
    await db.commit()
    return ok_response({"service_id": str(item.id), "code": item.code, "name": item.name})


@router.get("/catalog/services")
async def list_service_catalog(
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    services = (
        await db.execute(select(ServiceCatalogItem).where(ServiceCatalogItem.tenant_id == membership.tenant_id))
    ).scalars()
    return ok_response(
        {
            "items": [
                {"id": str(item.id), "code": item.code, "name": item.name, "price": float(item.price)}
                for item in services
            ]
        }
    )


@router.post("/invoices", dependencies=[Depends(require_permissions("billing.manage"))])
async def create_invoice(
    payload: InvoiceCreateRequest,
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    total = sum(item.quantity * item.unit_price for item in payload.line_items)
    invoice = Invoice(
        tenant_id=membership.tenant_id,
        patient_id=uuid.UUID(payload.patient_id),
        invoice_number=f"INV-{uuid.uuid4().hex[:10]}",
        status="pending",
        total_amount=total,
        paid_amount=0,
        due_amount=total,
        created_by=str(membership.user_id),
        updated_by=str(membership.user_id),
    )
    db.add(invoice)
    await db.flush()
    for item in payload.line_items:
        db.add(
            InvoiceLineItem(
                tenant_id=membership.tenant_id,
                invoice_id=invoice.id,
                description=item.description,
                quantity=item.quantity,
                unit_price=item.unit_price,
                line_total=item.quantity * item.unit_price,
            )
        )
    await db.commit()
    return ok_response({"invoice_id": str(invoice.id), "invoice_number": invoice.invoice_number, "status": invoice.status})


@router.post("/invoices/{invoice_id}/payments", dependencies=[Depends(require_permissions("billing.manage"))])
async def record_payment(
    invoice_id: str,
    payload: PaymentRecordRequest,
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    invoice = await db.get(Invoice, uuid.UUID(invoice_id))
    if not invoice or invoice.tenant_id != membership.tenant_id:
        raise AppException(ErrorCodes.RESOURCE_NOT_FOUND, "Invoice not found", 404)
    if payload.amount <= 0 or payload.amount > float(invoice.due_amount):
        raise AppException(ErrorCodes.INVOICE_PAYMENT_CONFLICT, "Payment amount is invalid", 422)

    payment = Payment(
        tenant_id=membership.tenant_id,
        invoice_id=invoice.id,
        amount=payload.amount,
        method=payload.method,
        paid_at=datetime.now(UTC),
        created_by=str(membership.user_id),
        updated_by=str(membership.user_id),
    )
    db.add(payment)
    await db.flush()
    db.add(
        Receipt(
            tenant_id=membership.tenant_id,
            payment_id=payment.id,
            receipt_number=f"RCPT-{uuid.uuid4().hex[:10]}",
            created_by=str(membership.user_id),
            updated_by=str(membership.user_id),
        )
    )
    invoice.paid_amount = float(invoice.paid_amount) + payload.amount
    invoice.due_amount = float(invoice.total_amount) - float(invoice.paid_amount)
    invoice.status = (
        InvoiceStatus.PAID.value if float(invoice.due_amount) == 0 else InvoiceStatus.PARTIALLY_PAID.value
    )
    invoice.updated_by = str(membership.user_id)
    await db.commit()
    return ok_response({"invoice_id": str(invoice.id), "status": invoice.status, "due_amount": float(invoice.due_amount)})


@router.post("/payments/{payment_id}/refund", dependencies=[Depends(require_permissions("billing.manage"))])
async def create_refund(
    payment_id: str,
    payload: RefundRequest,
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    payment = await db.get(Payment, uuid.UUID(payment_id))
    if not payment or payment.tenant_id != membership.tenant_id:
        raise AppException(ErrorCodes.RESOURCE_NOT_FOUND, "Payment not found", 404)
    if payload.amount <= 0 or payload.amount > float(payment.amount):
        raise AppException(ErrorCodes.INVOICE_PAYMENT_CONFLICT, "Refund amount is invalid", 422)

    refund = Refund(
        tenant_id=membership.tenant_id,
        payment_id=payment.id,
        amount=payload.amount,
        reason=payload.reason,
        created_by=str(membership.user_id),
        updated_by=str(membership.user_id),
    )
    db.add(refund)
    invoice = await db.get(Invoice, payment.invoice_id)
    if invoice:
        invoice.due_amount = float(invoice.due_amount) + payload.amount
        invoice.paid_amount = max(0, float(invoice.paid_amount) - payload.amount)
        invoice.status = InvoiceStatus.REFUNDED.value
        invoice.updated_by = str(membership.user_id)
    await db.commit()
    return ok_response({"refund_id": str(refund.id), "amount": float(refund.amount)})


@router.get("/invoices")
async def list_invoices(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: str | None = Query(default=None),
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    query = select(Invoice).where(Invoice.tenant_id == membership.tenant_id)
    if status:
        query = query.where(Invoice.status == status)
    all_rows = list((await db.execute(query)).scalars())
    total = len(all_rows)
    offset = (page - 1) * page_size
    invoices = all_rows[offset : offset + page_size]
    return ok_response(
        {
            "items": [
                {
                    "id": str(item.id),
                    "invoice_number": item.invoice_number,
                    "status": item.status,
                    "total_amount": float(item.total_amount),
                    "due_amount": float(item.due_amount),
                }
                for item in invoices
            ],
        },
        pagination=build_pagination_meta(page=page, page_size=page_size, total=total),
    )
