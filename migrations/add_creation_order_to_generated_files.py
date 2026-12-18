"""
Migracion Word 2.0.

Prepara una columna para ordenar documentos generados.

Compatible con SQLite y PostgreSQL.
Conserva los registros existentes.
"""

import os

from database import get_db_connection


def migrate_creation_order():
    """
    Anade creation_order si no existe.

    Modifica la estructura de generated_files,
    pero conserva los documentos anteriores.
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

        if "creation_order" not in columns:
            connection.execute(
                """
                ALTER TABLE generated_files
                ADD COLUMN creation_order BIGINT
                """
            )

        if os.getenv("DATABASE_URL"):
            # Preparar la secuencia de PostgreSQL.
            connection.execute(
                """
                CREATE SEQUENCE IF NOT EXISTS generated_file_creation_order_seq
                AS BIGINT
                START WITH 1
                INCREMENT BY 1
                """
            )

        else:
            # Preparar el contador para SQLite.
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS generated_file_counters (
                    counter_name TEXT PRIMARY KEY,
                    last_value BIGINT NOT NULL
                )
                """
            )

        connection.commit()

        return True