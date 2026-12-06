import time
from typing import Any, Dict, List, Optional
from urllib import error, request
import json

from config import AgentConfig


class AgentBrain:
    def __init__(self, config: AgentConfig) -> None:
        self.config = config

    def _call_gemini_with_retry(self, prompt: str) -> Optional[str]:
        if not self.config.gemini_api_key:
            return None

        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.config.gemini_model}:generateContent?key={self.config.gemini_api_key}"
        )
        payload = {
            "contents": [
                {
                    "parts": [{"text": prompt}],
                }
            ]
        }
        body = json.dumps(payload).encode("utf-8")

        for attempt in range(1, self.config.retry_attempts + 1):
            try:
                req = request.Request(
                    url,
                    data=body,
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with request.urlopen(req, timeout=20) as resp:
                    raw = resp.read().decode("utf-8")
                    parsed = json.loads(raw)
                    candidates = parsed.get("candidates", [])
                    if candidates:
                        parts = candidates[0].get("content", {}).get("parts", [])
                        texts = [p.get("text", "") for p in parts if p.get("text")]
                        if texts:
                            return "\n".join(texts).strip()
            except (error.URLError, error.HTTPError, TimeoutError, ValueError):
                if attempt < self.config.retry_attempts:
                    sleep_for = self.config.retry_backoff_seconds * attempt
                    time.sleep(sleep_for)

        return None

    @staticmethod
    def _format_history(history: List[Dict[str, Any]]) -> str:
        if not history:
            return "No prior chat history with this contact."
        lines = []
        for item in history:
            sender = item.get("sender", "unknown")
            channel = item.get("channel", "text")
            content = item.get("content", "")
            lines.append(f"[{channel}] {sender}: {content}")
        return "\n".join(lines)

    def generate_text_reply(
        self,
        phone_number: str,
        latest_message: str,
        history: List[Dict[str, Any]],
        display_name: Optional[str] = None,
    ) -> str:
        contact_label = display_name or phone_number
        history_block = self._format_history(history)

        prompt = (
            f"You are {self.config.agent_name} acting on behalf of {self.config.owner_name} on WhatsApp.\n"
            f"{self.config.owner_name} is currently busy with {self.config.busy_reason} and has not replied for at least "
            f"{self.config.text_reply_delay_seconds // 60} minutes.\n"
            f"Contact: {contact_label} ({phone_number})\n"
            f"Recent history:\n{history_block}\n\n"
            f"Latest incoming message: {latest_message}\n\n"
            f"Write a helpful, natural, concise reply matching the language and context of the conversation. "
            f"Mention briefly that {self.config.owner_name} is currently busy ({self.config.busy_reason}) "
            f"and will check back soon, while answering or acknowledging what they asked."
        )

        ai_reply = self._call_gemini_with_retry(prompt)
        if ai_reply:
            return ai_reply

        return (
            f"Assalam-o-Alaikum! I am {self.config.agent_name}. "
            f"{self.config.owner_name} is currently busy with {self.config.busy_reason}. "
            f"Your message ('{latest_message}') has been noted, and they will reply to you soon."
        )

    def generate_call_response(
        self,
        phone_number: str,
        call_type: str,
        attempt_count: int,
        history: List[Dict[str, Any]],
        display_name: Optional[str] = None,
    ) -> str:
        contact_label = display_name or phone_number
        history_block = self._format_history(history)

        prompt = (
            f"You are {self.config.agent_name} speaking live on an answered {call_type} call "
            f"on behalf of {self.config.owner_name} because {self.config.owner_name} missed "
            f"call attempt #{attempt_count} and is busy with {self.config.busy_reason}.\n"
            f"Caller: {contact_label} ({phone_number})\n"
            f"Recent history:\n{history_block}\n\n"
            f"Introduce yourself briefly as {self.config.owner_name}'s assistant, explain that "
            f"{self.config.owner_name} is currently busy with {self.config.busy_reason}, "
            f"and ask what message or question they want to leave so you can note it for {self.config.owner_name}."
        )

        ai_reply = self._call_gemini_with_retry(prompt)
        if ai_reply:
            return ai_reply

        return (
            f"Assalam-o-Alaikum, I am speaking as {self.config.owner_name}'s assistant. "
            f"{self.config.owner_name} is currently busy with {self.config.busy_reason}. "
            f"Please share your message or any important matter, and I will note it down and pass it on to them."
        )

    def build_summary_note(
        self,
        phone_number: str,
        event_type: str,
        incoming_detail: str,
        agent_response: str,
        display_name: Optional[str] = None,
    ) -> str:
        contact_label = display_name or phone_number

        prompt = (
            f"Create a very short, clear summary note for {self.config.owner_name} about a handled WhatsApp event.\n"
            f"Contact: {contact_label} ({phone_number})\n"
            f"Event type: {event_type}\n"
            f"What caller/sender asked or said: {incoming_detail}\n"
            f"What assistant replied or noted: {agent_response}\n\n"
            f"Keep it to 2-3 crisp lines so {self.config.owner_name} can review it quickly."
        )

        ai_note = self._call_gemini_with_retry(prompt)
        if ai_note:
            return ai_note

        return (
            f"[{event_type.upper()}] {contact_label} ({phone_number}): "
            f"Asked/said '{incoming_detail}' | Assistant responded: '{agent_response}'"
        )