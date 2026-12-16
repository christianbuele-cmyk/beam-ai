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
    No modifica la base de datos.
    """

    with get_db_connection() as connection:

        if os.getenv("DATABASE_URL"):
            result = connection.execute(
                """
                SELECT column_name
                FROM information_schema.columns
                WHERE table_name = 'generated_files'
                """
            ).fetchall()

            columns = [row["column_name"] for row in result]

        else:
            result = connection.execute(
                "PRAGMA table_info(generated_files)"
            ).fetchall()

            columns = [row["name"] for row in result]

        return "conversation_id" in columns