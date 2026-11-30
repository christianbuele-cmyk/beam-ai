import os
import re
import time
from uuid import uuid4

from database import get_db_connection


SESSION_KEY_PATTERN = re.compile(r"^[a-f0-9]{64}$")


def _validate_session_key(session_key: str) -> None:
    if not SESSION_KEY_PATTERN.fullmatch(session_key):
        raise ValueError("A valid per-session key is required for reminder storage.")


def save_reminder(session_key: str, message: str, remind_at: int) -> str:
    _validate_session_key(session_key)

    clean_message = message.strip()
    if not clean_message:
        raise ValueError("Reminder message cannot be empty.")

    reminder_id = str(uuid4())
    created_at = int(time.time())

    placeholders = (
        "%s, %s, %s, %s, %s, %s"
        if os.getenv("DATABASE_URL")
        else "?, ?, ?, ?, ?, ?"
    )

    with get_db_connection() as connection:
        connection.execute(
            f"""
            INSERT INTO reminders (
                id,
                session_key,
                message,
                remind_at,
                status,
                created_at
            )
            VALUES ({placeholders})
            """,
            (
                reminder_id,
                session_key,
                clean_message,
                remind_at,
                "pending",
                created_at
            )
        )
        connection.commit()

    return reminder_id

def get_due_reminders():
    now = int(time.time())

    placeholder = "%s" if os.getenv("DATABASE_URL") else "?"

    with get_db_connection() as connection:
        rows = connection.execute(
            f"""
            SELECT id, session_key, message, remind_at, status
            FROM reminders
            WHERE status = {placeholder}
              AND remind_at <= {placeholder}
            ORDER BY remind_at ASC
            """,
            (
                "pending",
                now
            )
        ).fetchall()

    return [dict(row) for row in rows]


def mark_reminder_sent(reminder_id: str, session_key: str) -> None:
    _validate_session_key(session_key)

    placeholder = "%s" if os.getenv("DATABASE_URL") else "?"

    with get_db_connection() as connection:
        connection.execute(
            f"""
            UPDATE reminders
            SET status = {placeholder}
            WHERE id = {placeholder}
              AND session_key = {placeholder}
              AND status = {placeholder}
            """,
            (
                "sent",
                reminder_id,
                session_key,
                "pending"
            )
        )

        connection.commit()
    placeholder = "%s" if os.getenv("DATABASE_URL") else "?"

    with get_db_connection() as connection:
        connection.execute(
            f"""
            UPDATE reminders
            SET status = {placeholder}
            WHERE id = {placeholder}
              AND status = {placeholder}
            """,
            (
                "sent",
                reminder_id,
                "pending"
            )
        )

        connection.commit()