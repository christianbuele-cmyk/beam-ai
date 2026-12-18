"""
Migracion Word 2.0.

Anade una marca temporal de alta precision a los documentos.

Compatible con SQLite y PostgreSQL.
Conserva los registros existentes.
"""

import os

from database import get_db_connection


def migrate_created_at_ns():
    """
    Anade created_at_ns si la columna no existe.

    Esta funcion modifica la estructura de la tabla
    cuando es necesario.
    """

    with get_db_connection() as connection:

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

        if not columns:
            raise RuntimeError(
                "La tabla generated_files no existe."
            )

        if "created_at_ns" in columns:
            return True

        connection.execute(
            """
            ALTER TABLE generated_files
            ADD COLUMN created_at_ns BIGINT
            """
        )

        connection.commit()

        return True