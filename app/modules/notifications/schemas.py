from pydantic import BaseModel, Field


class TemplateCreateRequest(BaseModel):
    event_key: str
    channel: str = "whatsapp"
    template_body: str


class NotificationSendRequest(BaseModel):
    patient_id: str | None = None
    phone: str
    event_key: str
    template_name: str
    variables: dict = Field(default_factory=dict)


class CommunicationPreferenceRequest(BaseModel):
    patient_id: str
    whatsapp_opt_in: bool
