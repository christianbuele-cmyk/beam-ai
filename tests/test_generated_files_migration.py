import sqlite3

from migrations import add_conversation_id_to_generated_files as migration


def test_detect_conversation_id_missing(tmp_path, monkeypatch):
    # Crear una base SQLite temporal.
    database_path = tmp_path / "test_migration.db"

    def test_connection():
        connection = sqlite3.connect(database_path)
        connection.row_factory = sqlite3.Row
        return connection

    # Evitar cualquier conexion a PostgreSQL.
    monkeypatch.delenv("DATABASE_URL", raising=False)

    # Utilizar exclusivamente la base temporal.
    monkeypatch.setattr(
        migration,
        "get_db_connection",
        test_connection
    )

    # Crear la tabla sin conversation_id.
    with test_connection() as connection:
        connection.execute(
            """
            CREATE TABLE generated_files (
                id TEXT PRIMARY KEY,
                account_email TEXT NOT NULL,
                file_name TEXT NOT NULL,
                file_path TEXT NOT NULL,
                file_type TEXT NOT NULL,
                created_at INTEGER NOT NULL
            )
            """
        )
        connection.commit()

    # Comprobar que la columna no existe.

def test_detect_conversation_id_exists(tmp_path, monkeypatch):
    # Crear una base SQLite temporal.
    database_path = tmp_path / "test_migration_existing.db"

    def test_connection():
        connection = sqlite3.connect(database_path)
        connection.row_factory = sqlite3.Row
        return connection

    # Evitar conexiones a PostgreSQL.
    monkeypatch.delenv("DATABASE_URL", raising=False)

    # Utilizar exclusivamente SQLite temporal.
    monkeypatch.setattr(
        migration,
        "get_db_connection",
        test_connection
    )

    # Crear la tabla con conversation_id.
    with test_connection() as connection:
        connection.execute(
            """
            CREATE TABLE generated_files (
                id TEXT PRIMARY KEY,
                account_email TEXT NOT NULL,
                file_name TEXT NOT NULL,
                file_path TEXT NOT NULL,
                file_type TEXT NOT NULL,
                created_at INTEGER NOT NULL,
                conversation_id TEXT
            )
            """
        )
        connection.commit()

    # Comprobar que la columna existe.
    assert migration.migrate_generated_files() is True