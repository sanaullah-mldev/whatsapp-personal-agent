import threading
from dataclasses import dataclass
from typing import Callable, Dict, Optional


@dataclass
class PendingTextJob:
    phone_number: str
    latest_message: str
    timer: threading.Timer


class ReplyTimerManager:
    def __init__(self, delay_seconds: int = 300) -> None:
        self.delay_seconds = delay_seconds
        self._lock = threading.Lock()
        self._pending_jobs: Dict[str, PendingTextJob] = {}

    def schedule_text_reply(
        self,
        phone_number: str,
        message_text: str,
        on_timeout_callback: Callable[[str, str], None],
    ) -> None:
        """
        Schedule or refresh a 5-minute (300s) reply timer for a contact.
        If another message comes from the same number before timeout,
        the previous timer is reset so the agent responds to the latest context.
        """
        with self._lock:
            existing = self._pending_jobs.get(phone_number)
            if existing is not None:
                existing.timer.cancel()

            def _run_callback() -> None:
                with self._lock:
                    job = self._pending_jobs.pop(phone_number, None)
                if job is not None:
                    on_timeout_callback(job.phone_number, job.latest_message)

            timer = threading.Timer(self.delay_seconds, _run_callback)
            timer.daemon = True
            self._pending_jobs[phone_number] = PendingTextJob(
                phone_number=phone_number,
                latest_message=message_text,
                timer=timer,
            )
            timer.start()

    def cancel_for_owner_reply(self, phone_number: str) -> bool:
        """
        Cancel any pending auto-reply timer when SanaUllah replies manually.
        Returns True if an active timer was cancelled.
        """
        with self._lock:
            job = self._pending_jobs.pop(phone_number, None)
            if job is not None:
                job.timer.cancel()
                return True
            return False

    def has_pending_timer(self, phone_number: str) -> bool:
        with self._lock:
            return phone_number in self._pending_jobs

    def cancel_all(self) -> None:
        with self._lock:
            for job in self._pending_jobs.values():
                job.timer.cancel()
            self._pending_jobs.clear()

    def get_pending_message(self, phone_number: str) -> Optional[str]:
        with self._lock:
            job = self._pending_jobs.get(phone_number)
            return job.latest_message if job else None