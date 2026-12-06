import os
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional


class MemoryStore:
    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        parent_dir = os.path.dirname(self.db_path)
        if parent_dir:
            os.makedirs(parent_dir, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=30.0)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS contacts (
                    phone_number TEXT PRIMARY KEY,
                    display_name TEXT,
                    first_seen_at TEXT NOT NULL,
                    last_interaction_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    phone_number TEXT NOT NULL,
                    sender TEXT NOT NULL,
                    channel TEXT NOT NULL,
                    content TEXT NOT NULL,
                    replied_by_owner INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS call_attempts (
                    phone_number TEXT PRIMARY KEY,
                    attempt_count INTEGER NOT NULL DEFAULT 0,
                    window_started_at TEXT NOT NULL,
                    last_call_type TEXT NOT NULL,
                    last_call_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS summary_notes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    phone_number TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    note_text TEXT NOT NULL,
                    seen_by_owner INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.commit()

    @staticmethod
    def _now_iso() -> str:
        return datetime.now(timezone.utc).isoformat()

    def upsert_contact(self, phone_number: str, display_name: Optional[str] = None) -> None:
        now = self._now_iso()
        with self._connect() as conn:
            existing = conn.execute(
                "SELECT phone_number, display_name FROM contacts WHERE phone_number = ?",
                (phone_number,),
            ).fetchone()

            if existing is None:
                conn.execute(
                    """
                    INSERT INTO contacts (phone_number, display_name, first_seen_at, last_interaction_at)
                    VALUES (?, ?, ?, ?)
                    """,
                    (phone_number, display_name, now, now),
                )
            else:
                final_name = display_name if display_name else existing["display_name"]
                conn.execute(
                    """
                    UPDATE contacts
                    SET display_name = ?, last_interaction_at = ?
                    WHERE phone_number = ?
                    """,
                    (final_name, now, phone_number),
                )
            conn.commit()

    def add_message(
        self,
        phone_number: str,
        sender: str,
        channel: str,
        content: str,
        replied_by_owner: bool = False,
        display_name: Optional[str] = None,
    ) -> None:
        self.upsert_contact(phone_number, display_name=display_name)
        now = self._now_iso()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO messages (phone_number, sender, channel, content, replied_by_owner, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    phone_number,
                    sender,
                    channel,
                    content,
                    1 if replied_by_owner else 0,
                    now,
                ),
            )
            conn.commit()

    def get_recent_messages(self, phone_number: str, limit: int = 10) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT sender, channel, content, replied_by_owner, created_at
                FROM messages
                WHERE phone_number = ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (phone_number, limit),
            ).fetchall()

        return [dict(row) for row in reversed(rows)]

    def record_missed_call(
        self,
        phone_number: str,
        call_type: str,
        window_minutes: int = 60,
        display_name: Optional[str] = None,
    ) -> int:
        self.upsert_contact(phone_number, display_name=display_name)
        now_dt = datetime.now(timezone.utc)
        now_iso = now_dt.isoformat()

        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT attempt_count, window_started_at
                FROM call_attempts
                WHERE phone_number = ?
                """,
                (phone_number,),
            ).fetchone()

            if row is None:
                new_count = 1
                window_start_iso = now_iso
            else:
                started_dt = datetime.fromisoformat(row["window_started_at"])
                if now_dt - started_dt > timedelta(minutes=window_minutes):
                    new_count = 1
                    window_start_iso = now_iso
                else:
                    new_count = int(row["attempt_count"]) + 1
                    window_start_iso = row["window_started_at"]

            conn.execute(
                """
                INSERT INTO call_attempts (phone_number, attempt_count, window_started_at, last_call_type, last_call_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(phone_number) DO UPDATE SET
                    attempt_count = excluded.attempt_count,
                    window_started_at = excluded.window_started_at,
                    last_call_type = excluded.last_call_type,
                    last_call_at = excluded.last_call_at
                """,
                (phone_number, new_count, window_start_iso, call_type, now_iso),
            )
            conn.commit()

        return new_count

    def reset_call_attempts(self, phone_number: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "DELETE FROM call_attempts WHERE phone_number = ?",
                (phone_number,),
            )
            conn.commit()

    def add_summary_note(self, phone_number: str, event_type: str, note_text: str) -> None:
        now = self._now_iso()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO summary_notes (phone_number, event_type, note_text, seen_by_owner, created_at)
                VALUES (?, ?, ?, 0, ?)
                """,
                (phone_number, event_type, note_text, now),
            )
            conn.commit()

    def get_unseen_notes(self) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, phone_number, event_type, note_text, created_at
                FROM summary_notes
                WHERE seen_by_owner = 0
                ORDER BY id ASC
                """
            ).fetchall()
        return [dict(row) for row in rows]

    def mark_notes_seen(self, note_ids: List[int]) -> None:
        if not note_ids:
            return
        placeholders = ",".join("?" for _ in note_ids)
        with self._connect() as conn:
            conn.execute(
                f"UPDATE summary_notes SET seen_by_owner = 1 WHERE id IN ({placeholders})",
                note_ids,
            )
            conn.commit()