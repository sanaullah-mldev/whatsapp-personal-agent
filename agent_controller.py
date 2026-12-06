from typing import Any, Callable, Dict, List, Optional

from ai_brain import AgentBrain
from config import AgentConfig
from memory_store import MemoryStore
from timer_manager import ReplyTimerManager

OutboundSender = Callable[[str, str, str], None]


class WhatsAppAgentController:
    def __init__(
        self,
        config: AgentConfig,
        memory: MemoryStore,
        timer_manager: ReplyTimerManager,
        brain: AgentBrain,
        outbound_sender: Optional[OutboundSender] = None,
    ) -> None:
        self.config = config
        self.memory = memory
        self.timer_manager = timer_manager
        self.brain = brain
        self.outbound_sender = outbound_sender

    def _dispatch_outbound(self, phone_number: str, channel: str, content: str) -> None:
        if self.outbound_sender is not None:
            self.outbound_sender(phone_number, channel, content)

    def handle_incoming_text(
        self,
        phone_number: str,
        message_text: str,
        display_name: Optional[str] = None,
    ) -> None:
        """
        Save incoming text message and start/reset the 5-minute (300s) reply timer.
        """
        self.memory.add_message(
            phone_number=phone_number,
            sender="contact",
            channel="text",
            content=message_text,
            replied_by_owner=False,
            display_name=display_name,
        )

        self.timer_manager.schedule_text_reply(
            phone_number=phone_number,
            message_text=message_text,
            on_timeout_callback=lambda num, msg: self._on_text_timeout(
                phone_number=num,
                latest_message=msg,
                display_name=display_name,
            ),
        )

    def handle_owner_reply(
        self,
        phone_number: str,
        reply_text: str,
        channel: str = "text",
    ) -> bool:
        """
        Called when SanaUllah replies manually.
        Cancels pending auto-reply timer for text and records owner's reply in history.
        """
        cancelled = self.timer_manager.cancel_for_owner_reply(phone_number)
        self.memory.reset_call_attempts(phone_number)
        self.memory.add_message(
            phone_number=phone_number,
            sender="owner",
            channel=channel,
            content=reply_text,
            replied_by_owner=True,
        )
        return cancelled

    def _on_text_timeout(
        self,
        phone_number: str,
        latest_message: str,
        display_name: Optional[str] = None,
    ) -> None:
        """
        Triggered after 5 minutes if SanaUllah has not replied.
        """
        history = self.memory.get_recent_messages(phone_number=phone_number, limit=10)
        reply_text = self.brain.generate_text_reply(
            phone_number=phone_number,
            latest_message=latest_message,
            history=history,
            display_name=display_name,
        )

        self.memory.add_message(
            phone_number=phone_number,
            sender="agent",
            channel="text",
            content=reply_text,
            replied_by_owner=False,
            display_name=display_name,
        )
        self._dispatch_outbound(phone_number, "text", reply_text)

        note_text = self.brain.build_summary_note(
            phone_number=phone_number,
            event_type="text_auto_reply",
            incoming_detail=latest_message,
            agent_response=reply_text,
            display_name=display_name,
        )
        self.memory.add_summary_note(
            phone_number=phone_number,
            event_type="text_auto_reply",
            note_text=note_text,
        )

    def handle_missed_call(
        self,
        phone_number: str,
        call_type: str = "audio",
        display_name: Optional[str] = None,
        caller_note: str = "Unanswered call attempt",
    ) -> Optional[str]:
        """
        Track audio/video call attempts within configured window (default 60 mins).
        Agent responds only when attempt_count >= call_trigger_attempt (default 2nd call).
        """
        attempt_count = self.memory.record_missed_call(
            phone_number=phone_number,
            call_type=call_type,
            window_minutes=self.config.call_attempt_window_minutes,
            display_name=display_name,
        )

        if attempt_count < self.config.call_trigger_attempt:
            return None

        history = self.memory.get_recent_messages(phone_number=phone_number, limit=10)
        response_text = self.brain.generate_call_response(
            phone_number=phone_number,
            call_type=call_type,
            attempt_count=attempt_count,
            history=history,
            display_name=display_name,
        )

        self.memory.add_message(
            phone_number=phone_number,
            sender="agent",
            channel=f"{call_type}_call",
            content=response_text,
            replied_by_owner=False,
            display_name=display_name,
        )
        self._dispatch_outbound(phone_number, f"{call_type}_call", response_text)

        note_text = self.brain.build_summary_note(
            phone_number=phone_number,
            event_type=f"{call_type}_call_attempt_{attempt_count}",
            incoming_detail=caller_note,
            agent_response=response_text,
            display_name=display_name,
        )
        self.memory.add_summary_note(
            phone_number=phone_number,
            event_type=f"{call_type}_call",
            note_text=note_text,
        )

        # Reset counter after handling so future calls start fresh
        self.memory.reset_call_attempts(phone_number)
        return response_text

    def get_and_clear_summary_notes(self) -> List[Dict[str, Any]]:
        """
        Return all unseen summary notes for SanaUllah and mark them as seen.
        """
        notes = self.memory.get_unseen_notes()
        note_ids = [int(n["id"]) for n in notes if "id" in n]
        self.memory.mark_notes_seen(note_ids)
        return notes