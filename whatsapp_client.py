import os
from typing import Any, Dict

import requests


class WhatsAppClient:
    def __init__(self) -> None:
        self.api_token = os.getenv("WHATSAPP_API_TOKEN", "").strip()
        self.phone_number_id = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "").strip()
        self.api_version = os.getenv("WHATSAPP_API_VERSION", "v21.0").strip()

    def is_configured(self) -> bool:
        return bool(self.api_token and self.phone_number_id)

    def send_text_message(self, recipient_phone: str, message_text: str) -> Dict[str, Any]:
        if not self.is_configured():
            return {
                "sent": False,
                "reason": "WHATSAPP_API_TOKEN or WHATSAPP_PHONE_NUMBER_ID is missing in .env",
            }

        url = f"https://graph.facebook.com/{self.api_version}/{self.phone_number_id}/messages"
        headers = {
            "Authorization": f"Bearer {self.api_token}",
            "Content-Type": "application/json",
        }
        payload = {
            "messaging_product": "whatsapp",
            "to": recipient_phone,
            "type": "text",
            "text": {"body": message_text},
        }

        response = requests.post(url, headers=headers, json=payload, timeout=15)
        response.raise_for_status()
        return {"sent": True, "response": response.json()}