import os
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse

load_dotenv()

from main import build_controller
from whatsapp_client import WhatsAppClient

app = FastAPI(title="WhatsApp Personal AI Agent Webhook")
controller = build_controller()
whatsapp_client = WhatsAppClient()


@app.get("/webhook")
def verify_webhook(
    hub_mode: Optional[str] = Query(default=None, alias="hub.mode"),
    hub_verify_token: Optional[str] = Query(default=None, alias="hub.verify_token"),
    hub_challenge: Optional[str] = Query(default=None, alias="hub.challenge"),
):
    expected_token = os.getenv("WHATSAPP_VERIFY_TOKEN", "")
    if hub_mode == "subscribe" and expected_token and hub_verify_token == expected_token:
        return PlainTextResponse(content=hub_challenge or "", status_code=200)
    raise HTTPException(status_code=403, detail="Webhook verification failed")


@app.post("/webhook")
async def receive_webhook(request: Request) -> Dict[str, Any]:
    payload = await request.json()
    entries = payload.get("entry", [])
    processed_events = 0
    delivery_results: List[Dict[str, Any]] = []

    for entry in entries:
        for change in entry.get("changes", []):
            value = change.get("value", {})
            for msg in value.get("messages", []):
                sender_phone = msg.get("from", "")
                msg_type = msg.get("type", "text")
                if sender_phone and msg_type == "text":
                    body_text = msg.get("text", {}).get("body", "")
                    if body_text:
                        reply_text = controller.handle_incoming_text(
                            phone_number=sender_phone,
                            message_text=body_text,
                        )
                        processed_events += 1
                        if reply_text:
                            send_status = whatsapp_client.send_text_message(
                                recipient_phone=sender_phone,
                                message_text=reply_text,
                            )
                            delivery_results.append(
                                {"to": sender_phone, "delivery": send_status}
                            )

    return {
        "status": "ok",
        "processed_events": processed_events,
        "delivery_results": delivery_results,
    }