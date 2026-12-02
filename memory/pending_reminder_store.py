import os
import re
import time

from database import get_db_connection


SESSION_KEY_PATTERN = re.compile(r"^[a-f0-9]{64}$")
CLARIFICATION_TTL_SECONDS = 15 * 60


def _validate_session_key(session_key: str) -> None:
    if not SESSION_KEY_PATTERN.fullmatch(session_key):
        raise ValueError(
            "A valid per-session key is required for pending reminder storage."
        )


def save_pending_clarification(
    session_key: str,
    original_message: str,
    reminder_message: str,
    clarification_question: str,
) -> None:
    _validate_session_key(session_key)

    original_message = original_message.strip()
    reminder_message = reminder_message.strip()
    clarification_question = clarification_question.strip()

    if not original_message:
        raise ValueError("Original reminder message cannot be empty.")

    if not reminder_message:
        raise ValueError("Reminder message cannot be empty.")

    if not clarification_question:
        raise ValueError("Clarification question cannot be empty.")

    now = int(time.time())
    expires_at = now + CLARIFICATION_TTL_SECONDS

    if os.getenv("DATABASE_URL"):
        placeholders = "%s, %s, %s, %s, %s, %s"

        sql = f"""
        INSERT INTO pending_reminder_clarifications (
            session_key,
            original_message,
            reminder_message,
            clarification_question,
            created_at,
            expires_at
        )
        VALUES ({placeholders})
        ON CONFLICT (session_key)
        DO UPDATE SET
            original_message = EXCLUDED.original_message,
            reminder_message = EXCLUDED.reminder_message,
            clarification_question = EXCLUDED.clarification_question,
            created_at = EXCLUDED.created_at,
            expires_at = EXCLUDED.expires_at
        """

    else:
        placeholders = "?, ?, ?, ?, ?, ?"

        sql = f"""
        INSERT INTO pending_reminder_clarifications (
            session_key,
            original_message,
            reminder_message,
            clarification_question,
            created_at,
            expires_at
        )
        VALUES ({placeholders})
        ON CONFLICT(session_key)
        DO UPDATE SET
            original_message = excluded.original_message,
            reminder_message = excluded.reminder_message,
            clarification_question = excluded.clarification_question,
            created_at = excluded.created_at,
            expires_at = excluded.expires_at
        """

    with get_db_connection() as connection:
        connection.execute(
            sql,
            (
                session_key,
                original_message,
                reminder_message,
                clarification_question,
                now,
                expires_at,
            ),
        )
        connection.commit()


def get_pending_clarification(session_key: str):
    _validate_session_key(session_key)

    now = int(time.time())
    placeholder = "%s" if os.getenv("DATABASE_URL") else "?"

    with get_db_connection() as connection:
        row = connection.execute(
            f"""
            SELECT
                session_key,
                original_message,
                reminder_message,
                clarification_question,
                created_at,
                expires_at
            FROM pending_reminder_clarifications
            WHERE session_key = {placeholder}
            """,
            (session_key,),
        ).fetchone()

        if not row:
            return None

        pending = dict(row)

        if pending["expires_at"] <= now:
            connection.execute(
                f"""
                DELETE FROM pending_reminder_clarifications
                WHERE session_key = {placeholder}
                """,
                (session_key,),
            )
            connection.commit()
            return None

        return pending


def delete_pending_clarification(session_key: str) -> None:
    _validate_session_key(session_key)

    placeholder = "%s" if os.getenv("DATABASE_URL") else "?"

    with get_db_connection() as connection:
        connection.execute(
            f"""
            DELETE FROM pending_reminder_clarifications
            WHERE session_key = {placeholder}
            """,
            (session_key,),
        )
        connection.commit()