"""
Migracion Word 2.0.

Asocia los documentos generados a sus conversaciones.

Compatible con SQLite y PostgreSQL.
Conserva los registros existentes.
"""

import os

from database import get_db_connection



def migrate_generated_files():
    """
    Comprueba si conversation_id existe en generated_files.
    Si falta, agrega la columna conservando los registros existentes.
    No modifica el esquema cuando la columna ya existe.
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
                "La tabla generated_files no existe. "
                "Inicializa la base de datos antes de ejecutar la migracion."
            )

        if "conversation_id" in columns:
            return True

        connection.execute(
            """
            ALTER TABLE generated_files
            ADD COLUMN conversation_id TEXT
            """
        )

        connection.commit()

        return True