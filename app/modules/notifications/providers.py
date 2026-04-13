class WhatsAppProvider:
    def send_template(self, phone: str, template_name: str, variables: dict) -> dict:
        raise NotImplementedError


class MetaWhatsAppProvider(WhatsAppProvider):
    def send_template(self, phone: str, template_name: str, variables: dict) -> dict:
        return {"provider": "meta", "phone": phone, "template": template_name, "variables": variables}


class TwilioWhatsAppProvider(WhatsAppProvider):
    def send_template(self, phone: str, template_name: str, variables: dict) -> dict:
        return {"provider": "twilio", "phone": phone, "template": template_name, "variables": variables}
