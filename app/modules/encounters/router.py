import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_tenant_scope, require_permissions
from app.common.error_codes import ErrorCodes
from app.common.responses import ok_response
from app.core.database import get_db_session
from app.core.exceptions import AppException
from app.modules.encounters.models import (
    Encounter,
    EncounterLabOrder,
    EncounterVital,
    Prescription,
    PrescriptionItem,
)
from app.modules.encounters.schemas import EncounterCreateRequest, EncounterUpdateRequest
from app.modules.users.models import UserMembership

router = APIRouter(prefix="/encounters")


@router.post("/", dependencies=[Depends(require_permissions("encounter.manage"))])
async def create_encounter(
    payload: EncounterCreateRequest,
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    encounter = Encounter(
        tenant_id=membership.tenant_id,
        facility_id=uuid.UUID(payload.facility_id),
        department_id=uuid.UUID(payload.department_id) if payload.department_id else None,
        patient_id=uuid.UUID(payload.patient_id),
        doctor_user_id=uuid.UUID(payload.doctor_user_id),
        appointment_id=uuid.UUID(payload.appointment_id) if payload.appointment_id else None,
        encounter_date=payload.encounter_date,
        chief_complaint=payload.chief_complaint,
        clinical_notes=payload.clinical_notes,
        diagnosis_text=payload.diagnosis_text,
        follow_up_date=payload.follow_up_date,
        created_by=str(membership.user_id),
        updated_by=str(membership.user_id),
    )
    db.add(encounter)
    await db.flush()

    if payload.vitals:
        db.add(
            EncounterVital(
                tenant_id=membership.tenant_id,
                encounter_id=encounter.id,
                **payload.vitals.model_dump(),
            )
        )

    prescription_id = None
    if payload.prescription_items:
        prescription = Prescription(
            tenant_id=membership.tenant_id,
            encounter_id=encounter.id,
            patient_id=encounter.patient_id,
            doctor_user_id=encounter.doctor_user_id,
            notes=payload.prescription_notes,
            created_by=str(membership.user_id),
            updated_by=str(membership.user_id),
        )
        db.add(prescription)
        await db.flush()
        prescription_id = prescription.id
        for item in payload.prescription_items:
            db.add(
                PrescriptionItem(
                    tenant_id=membership.tenant_id,
                    prescription_id=prescription.id,
                    medicine_name=item.medicine_name,
                    dosage=item.dosage,
                    frequency=item.frequency,
                    duration_days=item.duration_days,
                    instructions=item.instructions,
                )
            )

    lab_order_id = None
    if payload.ordered_lab_tests:
        lab_order = EncounterLabOrder(
            tenant_id=membership.tenant_id,
            encounter_id=encounter.id,
            patient_id=encounter.patient_id,
            ordered_tests=payload.ordered_lab_tests,
            created_by=str(membership.user_id),
            updated_by=str(membership.user_id),
        )
        db.add(lab_order)
        await db.flush()
        lab_order_id = lab_order.id

    await db.commit()
    return ok_response(
        {
            "encounter_id": str(encounter.id),
            "prescription_id": str(prescription_id) if prescription_id else None,
            "lab_order_id": str(lab_order_id) if lab_order_id else None,
            "status": encounter.status,
        }
    )


@router.patch("/{encounter_id}", dependencies=[Depends(require_permissions("encounter.manage"))])
async def update_encounter(
    encounter_id: str,
    payload: EncounterUpdateRequest,
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    encounter = (
        await db.execute(
            select(Encounter).where(
                Encounter.id == uuid.UUID(encounter_id),
                Encounter.tenant_id == membership.tenant_id,
            )
        )
    ).scalar_one_or_none()
    if not encounter:
        raise AppException(ErrorCodes.RESOURCE_NOT_FOUND, "Encounter not found", 404)

    for field, value in payload.model_dump(exclude_none=True).items():
        setattr(encounter, field, value)
    encounter.updated_by = str(membership.user_id)
    await db.commit()
    return ok_response({"encounter_id": str(encounter.id), "updated": True})


@router.get("/{encounter_id}/printable")
async def printable_encounter_summary(
    encounter_id: str,
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    encounter = (
        await db.execute(
            select(Encounter).where(
                Encounter.id == uuid.UUID(encounter_id),
                Encounter.tenant_id == membership.tenant_id,
            )
        )
    ).scalar_one_or_none()
    if not encounter:
        raise AppException(ErrorCodes.RESOURCE_NOT_FOUND, "Encounter not found", 404)

    vitals = (
        await db.execute(
            select(EncounterVital).where(
                EncounterVital.encounter_id == encounter.id,
                EncounterVital.tenant_id == membership.tenant_id,
            )
        )
    ).scalar_one_or_none()
    prescription = (
        await db.execute(
            select(Prescription).where(
                Prescription.encounter_id == encounter.id,
                Prescription.tenant_id == membership.tenant_id,
            )
        )
    ).scalar_one_or_none()
    items: list[PrescriptionItem] = []
    if prescription:
        items = list(
            (
                await db.execute(
                    select(PrescriptionItem).where(
                        PrescriptionItem.prescription_id == prescription.id,
                        PrescriptionItem.tenant_id == membership.tenant_id,
                    )
                )
            ).scalars()
        )
    lab_order = (
        await db.execute(
            select(EncounterLabOrder).where(
                EncounterLabOrder.encounter_id == encounter.id,
                EncounterLabOrder.tenant_id == membership.tenant_id,
            )
        )
    ).scalar_one_or_none()

    return ok_response(
        {
            "encounter": {
                "id": str(encounter.id),
                "encounter_date": str(encounter.encounter_date),
                "chief_complaint": encounter.chief_complaint,
                "clinical_notes": encounter.clinical_notes,
                "diagnosis_text": encounter.diagnosis_text,
                "follow_up_date": str(encounter.follow_up_date) if encounter.follow_up_date else None,
                "status": encounter.status,
            },
            "vitals": (
                {
                    "pulse": vitals.pulse,
                    "systolic_bp": vitals.systolic_bp,
                    "diastolic_bp": vitals.diastolic_bp,
                    "temperature_c": float(vitals.temperature_c) if vitals.temperature_c else None,
                    "spo2": vitals.spo2,
                    "respiratory_rate": vitals.respiratory_rate,
                    "notes": vitals.notes,
                }
                if vitals
                else None
            ),
            "prescription": {
                "id": str(prescription.id),
                "notes": prescription.notes,
                "items": [
                    {
                        "medicine_name": item.medicine_name,
                        "dosage": item.dosage,
                        "frequency": item.frequency,
                        "duration_days": item.duration_days,
                        "instructions": item.instructions,
                    }
                    for item in items
                ],
            }
            if prescription
            else None,
            "lab_order": (
                {
                    "id": str(lab_order.id),
                    "status": lab_order.status,
                    "ordered_tests": lab_order.ordered_tests,
                }
                if lab_order
                else None
            ),
            "follow_up_instructions": "Return on follow-up date or as clinically advised.",
        }
    )
