import os
import time
from uuid import uuid4

from database import get_db_connection


def save_generated_file(
    account_email: str,
    file_name: str,
    file_path: str,
    file_type: str
) -> str:
    """
    Registra un archivo generado y devuelve su identificador.
    """
    file_id = uuid4().hex
    created_at = int(time.time())

    placeholder = "%s" if os.getenv("DATABASE_URL") else "?"

    query = f"""
        INSERT INTO generated_files (
            id,
            account_email,
            file_name,
            file_path,
            file_type,
            created_at
        )
        VALUES (
            {", ".join([placeholder] * 6)}
        )
    """

    with get_db_connection() as connection:
        connection.execute(
            query,
            (
                file_id,
                account_email.strip().lower(),
                file_name,
                file_path,
                file_type,
                created_at
            )
        )
        connection.commit()

    return file_id


def get_generated_file(
    file_id: str,
    account_email: str
) -> dict | None:
    """
    Recupera un archivo únicamente si pertenece a la cuenta indicada.
    """
    if not file_id or not account_email:
        return None

    placeholder = "%s" if os.getenv("DATABASE_URL") else "?"

    query = f"""
        SELECT
            id,
            account_email,
            file_name,
            file_path,
            file_type,
            created_at
        FROM generated_files
        WHERE id = {placeholder}
          AND account_email = {placeholder}
    """

    with get_db_connection() as connection:
        result = connection.execute(
            query,
            (
                file_id,
                account_email.strip().lower()
            )
        ).fetchone()

    return dict(result) if result else None