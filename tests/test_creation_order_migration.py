import sqlite3

from migrations import add_creation_order_to_generated_files as migration


def test_creation_order_preserves_existing_documents(tmp_path, monkeypatch):
    database_path = tmp_path / "test_creation_order.db"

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

    # Crear tabla sin creation_order.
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
                conversation_id TEXT,
                created_at_ns BIGINT
            )
            """
        )

        connection.execute(
            """
            INSERT INTO generated_files (
                id, account_email, file_name, file_path,
                file_type, created_at, conversation_id, created_at_ns
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "documento_antiguo_001",
                "usuario@example.com",
                "informe_original.docx",
                "archivo_original.docx",
                "docx",
                1700000000,
                "conversacion_001",
                1700000000000000001
            )
        )
        connection.commit()

    # Ejecutar migración sobre SQLite temporal.
    assert migration.migrate_creation_order() is True

    with test_connection() as connection:
        columns = [
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(generated_files)"
            ).fetchall()
        ]

        assert "creation_order" in columns

        document = connection.execute(
            """
            SELECT id, created_at, conversation_id,
                   created_at_ns, creation_order
            FROM generated_files
            WHERE id = ?
            """,
            ("documento_antiguo_001",)
        ).fetchone()

        assert document is not None
        assert document["created_at"] == 1700000000
        assert document["conversation_id"] == "conversacion_001"
        assert document["created_at_ns"] == 1700000000000000001
        assert document["creation_order"] is None


def test_creation_order_migration_is_repeatable(tmp_path, monkeypatch):
    database_path = tmp_path / "test_creation_order_repeatable.db"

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

    # Crear tabla sin creation_order.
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
                conversation_id TEXT,
                created_at_ns BIGINT
            )
            """
        )
        connection.commit()

    # Primera ejecución: añadir la columna.
    assert migration.migrate_creation_order() is True

    # Segunda ejecución: detectar que ya existe.
    assert migration.migrate_creation_order() is True

    # Verificar que la columna aparece una sola vez.
    with test_connection() as connection:
        columns = [
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(generated_files)"
            ).fetchall()
        ]

        assert columns.count("creation_order") == 1


def test_creation_order_creates_sqlite_counter(tmp_path, monkeypatch):
    database_path = tmp_path / "test_creation_order_counter.db"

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

    # Crear la tabla documental original.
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
                conversation_id TEXT,
                created_at_ns BIGINT
            )
            """
        )
        connection.commit()

    # Ejecutar la migración en SQLite temporal.
    assert migration.migrate_creation_order() is True

    # Comprobar que existe la tabla auxiliar.
    with test_connection() as connection:
        result = connection.execute(
            """
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
              AND name = 'generated_file_counters'
            """
        ).fetchone()

        assert result is not None