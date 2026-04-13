import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_tenant_scope, require_permissions
from app.common.enums import NotificationStatus
from app.common.responses import ok_response
from app.core.database import get_db_session
from app.modules.notifications.models import (
    NotificationAttempt,
    NotificationLog,
    NotificationTemplate,
    PatientCommunicationPreference,
)
from app.modules.notifications.providers import MetaWhatsAppProvider
from app.modules.notifications.schemas import (
    CommunicationPreferenceRequest,
    NotificationSendRequest,
    TemplateCreateRequest,
)
from app.modules.users.models import UserMembership

router = APIRouter(prefix="/notifications/whatsapp")


@router.post("/templates", dependencies=[Depends(require_permissions("settings.config.manage"))])
async def create_template(
    payload: TemplateCreateRequest,
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    template = NotificationTemplate(
        tenant_id=membership.tenant_id,
        event_key=payload.event_key,
        channel=payload.channel,
        template_body=payload.template_body,
        created_by=str(membership.user_id),
        updated_by=str(membership.user_id),
    )
    db.add(template)
    await db.commit()
    return ok_response({"template_id": str(template.id), "event_key": template.event_key})


@router.post("/send", dependencies=[Depends(require_permissions("settings.config.manage"))])
async def send_notification(
    payload: NotificationSendRequest,
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    if payload.patient_id:
        pref = (
            await db.execute(
                select(PatientCommunicationPreference).where(
                    PatientCommunicationPreference.tenant_id == membership.tenant_id,
                    PatientCommunicationPreference.patient_id == uuid.UUID(payload.patient_id),
                )
            )
        ).scalar_one_or_none()
        if pref and not pref.whatsapp_opt_in:
            log = NotificationLog(
                tenant_id=membership.tenant_id,
                patient_id=uuid.UUID(payload.patient_id),
                event_key=payload.event_key,
                channel="whatsapp",
                status=NotificationStatus.SKIPPED.value,
                payload_json={"reason": "opt_out"},
                created_by=str(membership.user_id),
                updated_by=str(membership.user_id),
            )
            db.add(log)
            await db.commit()
            return ok_response({"status": "skipped"})

    provider = MetaWhatsAppProvider()
    send_result = provider.send_template(payload.phone, payload.template_name, payload.variables)
    log = NotificationLog(
        tenant_id=membership.tenant_id,
        patient_id=uuid.UUID(payload.patient_id) if payload.patient_id else None,
        event_key=payload.event_key,
        channel="whatsapp",
        status=NotificationStatus.SENT.value,
        payload_json=send_result,
        created_by=str(membership.user_id),
        updated_by=str(membership.user_id),
    )
    db.add(log)
    await db.flush()
    db.add(
        NotificationAttempt(
            tenant_id=membership.tenant_id,
            notification_log_id=log.id,
            attempt_no=1,
            status=NotificationStatus.SENT.value,
            created_by=str(membership.user_id),
            updated_by=str(membership.user_id),
        )
    )
    await db.commit()
    return ok_response({"notification_log_id": str(log.id), "status": log.status})


@router.post("/preferences", dependencies=[Depends(require_permissions("settings.config.manage"))])
async def set_preferences(
    payload: CommunicationPreferenceRequest,
    membership: UserMembership = Depends(get_tenant_scope),
    db: AsyncSession = Depends(get_db_session),
):
    existing = (
        await db.execute(
            select(PatientCommunicationPreference).where(
                PatientCommunicationPreference.tenant_id == membership.tenant_id,
                PatientCommunicationPreference.patient_id == uuid.UUID(payload.patient_id),
            )
        )
    ).scalar_one_or_none()
    if existing:
        existing.whatsapp_opt_in = payload.whatsapp_opt_in
        existing.updated_by = str(membership.user_id)
    else:
        db.add(
            PatientCommunicationPreference(
                tenant_id=membership.tenant_id,
                patient_id=uuid.UUID(payload.patient_id),
                whatsapp_opt_in=payload.whatsapp_opt_in,
                created_by=str(membership.user_id),
                updated_by=str(membership.user_id),
            )
        )
    await db.commit()
    return ok_response({"patient_id": payload.patient_id, "whatsapp_opt_in": payload.whatsapp_opt_in})
