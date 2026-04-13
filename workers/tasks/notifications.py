from workers.celery_app import celery_app


@celery_app.task(name="tasks.notifications.send_appointment_reminder")
def send_appointment_reminder(appointment_id: str) -> dict:
    # Placeholder task; actual WhatsApp integration is added in Phase 10.
    return {"appointment_id": appointment_id, "status": "queued"}
