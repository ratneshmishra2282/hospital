import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_tenant_scope, require_permissions
from app.common.error_codes import ErrorCodes
from app.common.pagination import build_pagination_meta
from app.common.responses import list_response, ok_response
from app.core.database import get_db_session
from app.core.exceptions import AppException
from app.modules.admissions.models import Admission
from app.modules.appointments.models import Appointment
from app.modules.billing.models import Invoice, Payment
from app.modules.encounters.models import Encounter, EncounterLabOrder, Prescription
from app.modules.lab.models import LabOrder
from app.modules.patients.models import Patient
from app.modules.patients.schemas import PatientCreateRequest, PatientUpdateRequest
from app.modules.patients.service import find_possible_duplicate_patients
from app.modules.users.models import UserMembership

router = APIRouter(prefix="/patients")


@router.post("/", dependencies=[Depends(require_permissions("patient.manage"))])
async def register_patient(
    payload: PatientCreateRequest,
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    existing_mrn = (
        await db.execute(
            select(Patient.id).where(
                Patient.tenant_id == membership.tenant_id,
                Patient.mrn == payload.mrn,
            )
        )
    ).scalar_one_or_none()
    if existing_mrn:
        raise AppException(ErrorCodes.VALIDATION_ERROR, "Patient MRN already exists", 409)

    duplicates = await find_possible_duplicate_patients(
        db=db,
        tenant_id=membership.tenant_id,
        full_name=payload.full_name,
        phone=payload.phone,
    )
    duplicate_warning = [
        {"id": str(item.id), "mrn": item.mrn, "full_name": item.full_name, "phone": item.phone}
        for item in duplicates
    ]

    patient = Patient(
        tenant_id=membership.tenant_id,
        facility_id=uuid.UUID(payload.facility_id) if payload.facility_id else None,
        mrn=payload.mrn,
        full_name=payload.full_name,
        dob=payload.dob,
        gender=payload.gender,
        phone=payload.phone,
        alternate_phone=payload.alternate_phone,
        address=payload.address,
        emergency_contact=payload.emergency_contact,
        blood_group=payload.blood_group,
        allergies=payload.allergies,
        chronic_conditions=payload.chronic_conditions,
        consent_flags=payload.consent_flags,
        created_by=str(membership.user_id),
        updated_by=str(membership.user_id),
    )
    db.add(patient)
    await db.commit()
    return ok_response(
        {
            "patient_id": str(patient.id),
            "mrn": patient.mrn,
            "duplicate_warning": duplicate_warning,
        }
    )


@router.patch("/{patient_id}", dependencies=[Depends(require_permissions("patient.manage"))])
async def update_patient(
    patient_id: str,
    payload: PatientUpdateRequest,
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    patient = (
        await db.execute(
            select(Patient).where(
                Patient.id == uuid.UUID(patient_id),
                Patient.tenant_id == membership.tenant_id,
            )
        )
    ).scalar_one_or_none()
    if not patient:
        raise AppException(ErrorCodes.RESOURCE_NOT_FOUND, "Patient was not found", 404)

    patch_data = payload.model_dump(exclude_unset=True)
    if "facility_id" in patch_data and patch_data["facility_id"]:
        patch_data["facility_id"] = uuid.UUID(patch_data["facility_id"])
    for key, value in patch_data.items():
        setattr(patient, key, value)
    patient.updated_by = str(membership.user_id)
    await db.commit()
    return ok_response({"patient_id": str(patient.id), "updated": True})


@router.get("/search")
async def search_patients(
    q: str = Query(min_length=1),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    pattern = f"%{q}%"
    all_rows = list(
        (
            await db.execute(
                select(Patient).where(
                    Patient.tenant_id == membership.tenant_id,
                    (
                        Patient.mrn.ilike(pattern)
                        | Patient.phone.ilike(pattern)
                        | Patient.full_name.ilike(pattern)
                    ),
                )
            )
        ).scalars()
    )
    total = len(all_rows)
    offset = (page - 1) * page_size
    rows = all_rows[offset : offset + page_size]
    return list_response(
        [
            {
                "id": str(item.id),
                "mrn": item.mrn,
                "full_name": item.full_name,
                "phone": item.phone,
                "status": item.status,
            }
            for item in rows
        ],
        pagination=build_pagination_meta(page=page, page_size=page_size, total=total),
    )


@router.get("/{patient_id}/timeline")
async def patient_timeline(
    patient_id: str,
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    patient = (
        await db.execute(
            select(Patient).where(
                Patient.id == uuid.UUID(patient_id),
                Patient.tenant_id == membership.tenant_id,
            )
        )
    ).scalar_one_or_none()
    if not patient:
        raise AppException(ErrorCodes.RESOURCE_NOT_FOUND, "Patient was not found", 404)

    appointments = (
        await db.execute(
            select(Appointment).where(
                Appointment.tenant_id == membership.tenant_id,
                Appointment.patient_id == patient.id,
            )
        )
    ).scalars()
    encounters = (
        await db.execute(
            select(Encounter).where(
                Encounter.tenant_id == membership.tenant_id,
                Encounter.patient_id == patient.id,
            )
        )
    ).scalars()
    admissions = (
        await db.execute(
            select(Admission).where(
                Admission.tenant_id == membership.tenant_id,
                Admission.patient_id == patient.id,
            )
        )
    ).scalars()
    prescriptions = (
        await db.execute(
            select(Prescription).where(
                Prescription.tenant_id == membership.tenant_id,
                Prescription.patient_id == patient.id,
            )
        )
    ).scalars()
    lab_orders = (
        await db.execute(
            select(LabOrder).where(
                LabOrder.tenant_id == membership.tenant_id,
                LabOrder.patient_id == patient.id,
            )
        )
    ).scalars()
    encounter_lab_orders = (
        await db.execute(
            select(EncounterLabOrder).where(
                EncounterLabOrder.tenant_id == membership.tenant_id,
                EncounterLabOrder.patient_id == patient.id,
            )
        )
    ).scalars()
    invoices = (
        await db.execute(
            select(Invoice).where(
                Invoice.tenant_id == membership.tenant_id,
                Invoice.patient_id == patient.id,
            )
        )
    ).scalars()
    payments = (
        await db.execute(
            select(Payment)
            .join(Invoice, Payment.invoice_id == Invoice.id)
            .where(
                Payment.tenant_id == membership.tenant_id,
                Invoice.patient_id == patient.id,
            )
        )
    ).scalars()

    return ok_response(
        {
            "patient": {"id": str(patient.id), "mrn": patient.mrn, "full_name": patient.full_name},
            "timeline": {
                "appointments": [{"id": str(item.id), "status": item.status} for item in appointments],
                "encounters": [{"id": str(item.id), "status": item.status} for item in encounters],
                "admissions": [{"id": str(item.id), "status": item.status} for item in admissions],
                "prescriptions": [{"id": str(item.id)} for item in prescriptions],
                "lab_orders_results": [
                    {"id": str(item.id), "status": item.status} for item in lab_orders
                ]
                + [{"id": str(item.id), "status": item.status} for item in encounter_lab_orders],
                "invoices_payments": {
                    "invoices": [{"id": str(item.id), "status": item.status} for item in invoices],
                    "payments": [{"id": str(item.id), "amount": float(item.amount)} for item in payments],
                },
            },
        }
    )
