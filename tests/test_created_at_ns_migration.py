import sqlite3

from migrations import add_created_at_ns_to_generated_files as migration


def test_add_created_at_ns_preserves_documents(tmp_path, monkeypatch):
    database_path = tmp_path / "test_created_at_ns.db"

    def test_connection():
        connection = sqlite3.connect(database_path)
        connection.row_factory = sqlite3.Row
        return connection

    # Evitar cualquier conexión a PostgreSQL.
    monkeypatch.delenv("DATABASE_URL", raising=False)

    # Utilizar exclusivamente SQLite temporal.
    monkeypatch.setattr(
        migration,
        "get_db_connection",
        test_connection
    )

    # Crear una tabla antigua.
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

        # Registrar un documento anterior a la migración.
        connection.execute(
            """
            INSERT INTO generated_files (
                id,
                account_email,
                file_name,
                file_path,
                file_type,
                created_at,
                conversation_id
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "documento_antiguo_001",
                "usuario@example.com",
                "informe_original.docx",
                "archivo_original.docx",
                "docx",
                1700000000,
                "conversacion_001"
            )
        )
        connection.commit()

    # Ejecutar la migración en SQLite temporal.
    assert migration.migrate_created_at_ns() is True

    # Comprobar la nueva columna y conservar el documento.
    with test_connection() as connection:
        columns = [
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(generated_files)"
            ).fetchall()
        ]

        assert "created_at_ns" in columns

        document = connection.execute(
            """
            SELECT id, created_at, conversation_id, created_at_ns
            FROM generated_files
            WHERE id = ?
            """,
            ("documento_antiguo_001",)
        ).fetchone()

        assert document is not None
        assert document["created_at"] == 1700000000
        assert document["conversation_id"] == "conversacion_001"
        assert document["created_at_ns"] is None


def test_created_at_ns_migration_is_repeatable(tmp_path, monkeypatch):
    database_path = tmp_path / "test_repeatable.db"

    def test_connection():
        connection = sqlite3.connect(database_path)
        connection.row_factory = sqlite3.Row
        return connection

    # Evitar conexiones a PostgreSQL.
    monkeypatch.delenv("DATABASE_URL", raising=False)

    # Utilizar SQLite temporal.
    monkeypatch.setattr(
        migration,
        "get_db_connection",
        test_connection
    )

    # Crear tabla sin created_at_ns.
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

    # Primera ejecución.
    assert migration.migrate_created_at_ns() is True

    # Segunda ejecución: no debe fallar.
    assert migration.migrate_created_at_ns() is True

    # La columna debe existir una sola vez.
    with test_connection() as connection:
        columns = [
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(generated_files)"
            ).fetchall()
        ]

        assert columns.count("created_at_ns") == 1