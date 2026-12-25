import os
import re
import time

from database import get_db_connection


SESSION_KEY_PATTERN = re.compile(r"^[a-f0-9]{64}$")
DOCUMENT_TTL_SECONDS = 15 * 60


def save_pending_document(
    session_key: str,
    account_email: str,
    conversation_id: str,
    original_message: str,
) -> None:
    if not SESSION_KEY_PATTERN.fullmatch(session_key):
        raise ValueError("Invalid session key.")

    account_email = account_email.strip().lower()
    conversation_id = conversation_id.strip()
    original_message = original_message.strip()

    if not account_email:
        raise ValueError("Account email is required.")

    if not conversation_id:
        raise ValueError("Conversation ID is required.")

    if not original_message:
        raise ValueError("Document request cannot be empty.")

    now = int(time.time())
    expires_at = now + DOCUMENT_TTL_SECONDS

    if os.getenv("DATABASE_URL"):
        placeholders = "%s, %s, %s, %s, %s, %s"
        conflict = """
        ON CONFLICT (session_key)
        DO UPDATE SET
            account_email = EXCLUDED.account_email,
            conversation_id = EXCLUDED.conversation_id,
            original_message = EXCLUDED.original_message,
            created_at = EXCLUDED.created_at,
            expires_at = EXCLUDED.expires_at
        """
    else:
        placeholders = "?, ?, ?, ?, ?, ?"
        conflict = """
        ON CONFLICT(session_key)
        DO UPDATE SET
            account_email = excluded.account_email,
            conversation_id = excluded.conversation_id,
            original_message = excluded.original_message,
            created_at = excluded.created_at,
            expires_at = excluded.expires_at
        """

    sql = f"""
        INSERT INTO pending_document_clarifications (
            session_key,
            account_email,
            conversation_id,
            original_message,
            created_at,
            expires_at
        )
        VALUES ({placeholders})
        {conflict}
    """

    with get_db_connection() as connection:
        connection.execute(
            sql,
            (
                session_key,
                account_email,
                conversation_id,
                original_message,
                now,
                expires_at,
            ),
        )
        connection.commit()



def get_pending_document(
    session_key: str,
    account_email: str,
    conversation_id: str,
):
    if not SESSION_KEY_PATTERN.fullmatch(session_key):
        raise ValueError("Invalid session key.")

    account_email = account_email.strip().lower()
    conversation_id = conversation_id.strip()

    if not account_email or not conversation_id:
        return None

    placeholder = "%s" if os.getenv("DATABASE_URL") else "?"
    now = int(time.time())

    with get_db_connection() as connection:
        row = connection.execute(
            f"""
            SELECT
                session_key,
                account_email,
                conversation_id,
                original_message,
                created_at,
                expires_at
            FROM pending_document_clarifications
            WHERE session_key = {placeholder}
              AND account_email = {placeholder}
              AND conversation_id = {placeholder}
            """,
            (session_key, account_email, conversation_id),
        ).fetchone()

        if not row:
            return None

        pending = dict(row)

        if pending["expires_at"] <= now:
            connection.execute(
                f"""
                DELETE FROM pending_document_clarifications
                WHERE session_key = {placeholder}
                """,
                (session_key,),
            )
            connection.commit()
            return None

        return pending


def delete_pending_document(
    session_key: str,
    account_email: str,
    conversation_id: str,
) -> None:
    if not SESSION_KEY_PATTERN.fullmatch(session_key):
        raise ValueError("Invalid session key.")

    account_email = account_email.strip().lower()
    conversation_id = conversation_id.strip()

    if not account_email or not conversation_id:
        return

    placeholder = "%s" if os.getenv("DATABASE_URL") else "?"

    with get_db_connection() as connection:
        connection.execute(
            f"""
            DELETE FROM pending_document_clarifications
            WHERE session_key = {placeholder}
              AND account_email = {placeholder}
              AND conversation_id = {placeholder}
            """,
            (session_key, account_email, conversation_id),
        )
        connection.commit()