import os
import time
from uuid import uuid4

from database import get_db_connection


def save_generated_file(
    account_email: str,
    file_name: str,
    file_path: str,
    file_type: str,
    conversation_id: str = ""
) -> str:
    """
    Registra un archivo generado y devuelve su identificador.

    conversation_id es opcional para mantener la compatibilidad
    con las llamadas existentes.
    """
    file_id = uuid4().hex
    created_at = int(time.time())
    created_at_ns = time.time_ns()


    placeholder = "%s" if os.getenv("DATABASE_URL") else "?"
    clean_conversation_id = str(conversation_id or "").strip()

    base_columns = [
        "id",
        "account_email",
        "file_name",
        "file_path",
        "file_type",
        "created_at",
    ]

    base_values = [
        file_id,
        account_email.strip().lower(),
        file_name,
        file_path,
        file_type,
        created_at,
    ]

    with get_db_connection() as connection:

        # Reservar la escritura en SQLite antes de asignar el orden.
        if not os.getenv("DATABASE_URL"):
            connection.execute("BEGIN IMMEDIATE")

        if os.getenv("DATABASE_URL"):
            result = connection.execute(
                """
                SELECT column_name
                FROM information_schema.columns
                WHERE table_schema = current_schema()
                  AND table_name = 'generated_files'
                """
            ).fetchall()

            columns = [row["column_name"] for row in result]

        else:
            result = connection.execute(
                "PRAGMA table_info(generated_files)"
            ).fetchall()

            columns = [row["name"] for row in result]

        has_conversation_id = "conversation_id" in columns
        has_created_at_ns = "created_at_ns" in columns
        has_creation_order = "creation_order" in columns

        creation_order = None

        if has_creation_order and not os.getenv("DATABASE_URL"):
            # Inicializar el contador si todavía no existe.
            connection.execute(
                """
                INSERT OR IGNORE INTO generated_file_counters (
                    counter_name, last_value
                )
                VALUES ('generated_files', 0)
                """
            )

            # Incrementar dentro de la transacción protegida.
            connection.execute(
                """
                UPDATE generated_file_counters
                SET last_value = last_value + 1
                WHERE counter_name = 'generated_files'
                """
            )

            result = connection.execute(
                """
                SELECT last_value
                FROM generated_file_counters
                WHERE counter_name = 'generated_files'
                """
            ).fetchone()

            creation_order = result["last_value"]

        if has_creation_order and os.getenv("DATABASE_URL"):
            # Obtener el siguiente numero de la secuencia PostgreSQL.
            result = connection.execute(
                """
                SELECT nextval('generated_file_creation_order_seq')
                AS creation_order
                """
            ).fetchone()

            creation_order = result["creation_order"]

        columns_to_insert = list(base_columns)
        values_to_insert = list(base_values)

        if has_conversation_id and clean_conversation_id:
            columns_to_insert.append("conversation_id")
            values_to_insert.append(clean_conversation_id)

        if has_created_at_ns:
            columns_to_insert.append("created_at_ns")
            values_to_insert.append(created_at_ns)

        if has_creation_order and creation_order is not None:
            columns_to_insert.append("creation_order")
            values_to_insert.append(creation_order)

        columns_sql = ", ".join(columns_to_insert)
        placeholders_sql = ", ".join(
            [placeholder] * len(values_to_insert)
        )

        query = f"""
            INSERT INTO generated_files (
                {columns_sql}
            )
            VALUES (
                {placeholders_sql}
            )
        """

        connection.execute(
            query,
            tuple(values_to_insert)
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


def get_latest_generated_file(
    account_email: str,
    conversation_id: str
) -> dict | None:
    """
    Recupera el ultimo archivo generado en una conversacion.

    La busqueda debe estar limitada al propietario
    y a la conversacion indicada.
    """
    if not account_email or not conversation_id:
        return None

    clean_email = account_email.strip().lower()
    clean_conversation_id = conversation_id.strip()

    if not clean_email or not clean_conversation_id:
        return None

    placeholder = "%s" if os.getenv("DATABASE_URL") else "?"

    query = f"""
        SELECT
            id,
            account_email,
            file_name,
            file_path,
            file_type,
            created_at,
            conversation_id
        FROM generated_files
        WHERE account_email = {placeholder}
          AND conversation_id = {placeholder}
        ORDER BY created_at DESC, id DESC
        LIMIT 1
    """

    with get_db_connection() as connection:

        # Comprobar si la columna existe antes de consultar.
        if os.getenv("DATABASE_URL"):
            columns_result = connection.execute(
                """
                SELECT column_name
                FROM information_schema.columns
                WHERE table_schema = current_schema()
                AND table_name = 'generated_files'
                """
            ).fetchall()

            columns = [row["column_name"] for row in columns_result]

        else:
            columns_result = connection.execute(
                "PRAGMA table_info(generated_files)"
            ).fetchall()

            columns = [row["name"] for row in columns_result]

        # Mantener compatibilidad con tablas antiguas.
        if "conversation_id" not in columns:
            return None

        # Priorizar el orden secuencial cuando este disponible.
        if "creation_order" in columns:
            query = query.replace(
                "ORDER BY created_at DESC, id DESC",
                "ORDER BY (creation_order IS NULL) ASC, creation_order DESC, created_at DESC, id DESC"
            )

        # Mantener alta precision cuando no exista orden secuencial.
        elif "created_at_ns" in columns:
            query = query.replace(
                "ORDER BY created_at DESC, id DESC",
                "ORDER BY COALESCE(created_at_ns, created_at * 1000000000) DESC, id DESC"
            )

        result = connection.execute(
            query,
            (
                clean_email,
                clean_conversation_id
            )
        ).fetchone()

    return dict(result) if result else None