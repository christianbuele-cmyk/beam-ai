import hashlib
import os
import secrets
import time

from database import get_db_connection


AUTH_SESSION_LIFETIME = 60 * 60 * 24 * 7


def _hash_token(token: str) -> str:
    return hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()


def create_auth_session(
    account_email: str,
    session_id: str
) -> str:
    token = secrets.token_urlsafe(32)
    token_hash = _hash_token(token)

    now = int(time.time())
    expires_at = now + AUTH_SESSION_LIFETIME

    placeholders = (
        "%s, %s, %s, %s, %s, %s"
        if os.getenv("DATABASE_URL")
        else "?, ?, ?, ?, ?, ?"
    )

    with get_db_connection() as connection:
        connection.execute(
            f"""
            INSERT INTO auth_sessions (
                token_hash,
                account_email,
                session_id,
                created_at,
                expires_at,
                last_used_at
            )
            VALUES ({placeholders})
            """,
            (
                token_hash,
                account_email,
                session_id,
                now,
                expires_at,
                now
            )
        )

        connection.commit()

    return token

def validate_auth_session(token: str):
    if not token:
        return None

    token_hash = _hash_token(token)
    now = int(time.time())

    placeholder = "%s" if os.getenv("DATABASE_URL") else "?"

    with get_db_connection() as connection:
        row = connection.execute(
            f"""
            SELECT
                account_email,
                session_id,
                expires_at,
                revoked_at
            FROM auth_sessions
            WHERE token_hash = {placeholder}
            """,
            (token_hash,)
        ).fetchone()

        if row is None:
            return None

        if row["revoked_at"] is not None:
            return None

        if int(row["expires_at"]) <= now:
            return None

        connection.execute(
            f"""
            UPDATE auth_sessions
            SET last_used_at = {placeholder}
            WHERE token_hash = {placeholder}
            """,
            (
                now,
                token_hash
            )
        )

        connection.commit()

    return {
        "account_email": row["account_email"],
        "session_id": row["session_id"]
    }

def revoke_auth_session(token: str) -> None:
    if not token:
        return

    token_hash = _hash_token(token)
    now = int(time.time())

    placeholder = "%s" if os.getenv("DATABASE_URL") else "?"

    with get_db_connection() as connection:
        connection.execute(
            f"""
            UPDATE auth_sessions
            SET revoked_at = {placeholder}
            WHERE token_hash = {placeholder}
              AND revoked_at IS NULL
            """,
            (
                now,
                token_hash
            )
        )

        connection.commit()

def revoke_all_auth_sessions(account_email: str) -> None:
    now = int(time.time())

    placeholder = "%s" if os.getenv("DATABASE_URL") else "?"

    with get_db_connection() as connection:
        connection.execute(
            f"""
            UPDATE auth_sessions
            SET revoked_at = {placeholder}
            WHERE account_email = {placeholder}
              AND revoked_at IS NULL
            """,
            (
                now,
                account_email
            )
        )

        connection.commit()
