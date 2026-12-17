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


    # Registrar un documento anterior a la migracion.
    with test_connection() as connection:
        connection.execute(
            """
            INSERT INTO generated_files (
                id,
                account_email,
                file_name,
                file_path,
                file_type,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                "documento_antiguo_001",
                "usuario@example.com",
                "informe_original.docx",
                "archivo_original.docx",
                "docx",
                1700000000
            )
        )
        connection.commit()



    # Ejecutar la migracion sobre SQLite temporal.
    assert migration.migrate_generated_files() is True

    # Comprobar que conversation_id se ha creado.
    with test_connection() as connection:
        columns = [
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(generated_files)"
            ).fetchall()
        ]

    assert "conversation_id" in columns
    # Ejecutar nuevamente la migracion.
    assert migration.migrate_generated_files() is True

    # Verificar que el documento antiguo conserva sus datos.
    with test_connection() as connection:
        document = connection.execute(
            """
            SELECT *
            FROM generated_files
            WHERE id = ?
            """,
            ("documento_antiguo_001",)
        ).fetchone()

    assert document is not None
    assert document["account_email"] == "usuario@example.com"
    assert document["file_name"] == "informe_original.docx"
    assert document["file_path"] == "archivo_original.docx"
    assert document["file_type"] == "docx"
    assert document["created_at"] == 1700000000
    assert document["conversation_id"] is None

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


def test_generated_files_table_missing(tmp_path, monkeypatch):
    import pytest

    database_path = tmp_path / "test_missing_table.db"

    def test_connection():
        connection = sqlite3.connect(database_path)
        connection.row_factory = sqlite3.Row
        return connection

    # Impedir conexiones a PostgreSQL.
    monkeypatch.delenv("DATABASE_URL", raising=False)

    # Utilizar exclusivamente SQLite temporal.
    monkeypatch.setattr(
        migration,
        "get_db_connection",
        test_connection
    )

    # No crear la tabla generated_files.
    with pytest.raises(
        RuntimeError,
        match="La tabla generated_files no existe"
    ):
        migration.migrate_generated_files()


def test_save_generated_file_without_conversation_column(
    tmp_path, monkeypatch
):
    from memory import generated_file_store

    database_path = tmp_path / "test_old_schema.db"

    def test_connection():
        connection = sqlite3.connect(database_path)
        connection.row_factory = sqlite3.Row
        return connection

    monkeypatch.delenv("DATABASE_URL", raising=False)

    monkeypatch.setattr(
        generated_file_store,
        "get_db_connection",
        test_connection
    )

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

    file_id = generated_file_store.save_generated_file(
        account_email="usuario@example.com",
        file_name="informe.docx",
        file_path="informe.docx",
        file_type="docx",
        conversation_id="chat_123"
    )

    with test_connection() as connection:
        record = connection.execute(
            "SELECT * FROM generated_files WHERE id = ?",
            (file_id,)
        ).fetchone()

    assert record is not None
    assert record["account_email"] == "usuario@example.com"
    assert record["file_name"] == "informe.docx"


def test_save_generated_file_with_conversation_column(
    tmp_path, monkeypatch
):
    from memory import generated_file_store

    database_path = tmp_path / "test_new_schema.db"

    def test_connection():
        connection = sqlite3.connect(database_path)
        connection.row_factory = sqlite3.Row
        return connection

    monkeypatch.delenv("DATABASE_URL", raising=False)

    monkeypatch.setattr(
        generated_file_store,
        "get_db_connection",
        test_connection
    )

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

    file_id = generated_file_store.save_generated_file(
        account_email="usuario@example.com",
        file_name="informe_nuevo.docx",
        file_path="informe_nuevo.docx",
        file_type="docx",
        conversation_id="chat_456"
    )

    with test_connection() as connection:
        record = connection.execute(
            "SELECT * FROM generated_files WHERE id = ?",
            (file_id,)
        ).fetchone()

    assert record is not None
    assert record["conversation_id"] == "chat_456"