import os
from dataclasses import dataclass


def _get_env(key: str, default: str) -> str:
    value = os.getenv(key)
    if value is None or value.strip() == "":
        return default
    return value.strip()


@dataclass(frozen=True)
class AgentConfig:
    owner_name: str
    agent_name: str
    busy_reason: str
    text_reply_delay_seconds: int
    summary_target: str
    call_trigger_attempt: int
    call_attempt_window_minutes: int
    whatsapp_api_token: str
    whatsapp_phone_number_id: str
    whatsapp_verify_token: str
    gemini_api_key: str
    gemini_model: str
    db_path: str
    retry_attempts: int
    retry_backoff_seconds: int


def load_config() -> AgentConfig:
    return AgentConfig(
        owner_name=_get_env("OWNER_NAME", "SanaUllah"),
        agent_name=_get_env("AGENT_NAME", "SanaUllah Assistant"),
        busy_reason=_get_env("BUSY_REASON", "study or working on a project"),
        text_reply_delay_seconds=int(_get_env("TEXT_REPLY_DELAY_SECONDS", "300")),
        summary_target=_get_env("SUMMARY_TARGET", "self"),
        call_trigger_attempt=int(_get_env("CALL_TRIGGER_ATTEMPT", "2")),
        call_attempt_window_minutes=int(_get_env("CALL_ATTEMPT_WINDOW_MINUTES", "60")),
        whatsapp_api_token=_get_env("WHATSAPP_API_TOKEN", ""),
        whatsapp_phone_number_id=_get_env("WHATSAPP_PHONE_NUMBER_ID", ""),
        whatsapp_verify_token=_get_env("WHATSAPP_VERIFY_TOKEN", ""),
        gemini_api_key=_get_env("GEMINI_API_KEY", ""),
        gemini_model=_get_env("GEMINI_MODEL", "gemini-2.5-flash"),
        db_path=_get_env("DB_PATH", "data/agent_memory.db"),
        retry_attempts=int(_get_env("RETRY_ATTEMPTS", "3")),
        retry_backoff_seconds=int(_get_env("RETRY_BACKOFF_SECONDS", "2")),
    )