import sqlite3

from memory import generated_file_store


def test_recover_latest_document(isolated_database):

    # Crear tabla con soporte para conversation_id.
    with sqlite3.connect(isolated_database) as connection:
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

    # Registrar el primer documento.
    first_id = generated_file_store.save_generated_file(
        account_email="usuario@example.com",
        file_name="primer_documento.docx",
        file_path="primer_documento.docx",
        file_type="docx",
        conversation_id="conversacion_001"
    )

    # Registrar el segundo documento.
    second_id = generated_file_store.save_generated_file(
        account_email="usuario@example.com",
        file_name="segundo_documento.docx",
        file_path="segundo_documento.docx",
        file_type="docx",
        conversation_id="conversacion_001"
    )

    # Establecer fechas diferentes para evitar empates.
    with sqlite3.connect(isolated_database) as connection:
        connection.execute(
            "UPDATE generated_files SET created_at = ? WHERE id = ?",
            (1700000000, first_id)
        )

        connection.execute(
            "UPDATE generated_files SET created_at = ? WHERE id = ?",
            (1700000001, second_id)
        )

        connection.commit()

    # Recuperar el documento más reciente.
    result = generated_file_store.get_latest_generated_file(
        account_email="usuario@example.com",
        conversation_id="conversacion_001"
    )

    assert result is not None
    assert result["id"] == second_id
    assert result["id"] != first_id


def test_recovery_rejects_other_user(isolated_database):

    # Crear tabla temporal con conversation_id.
    with sqlite3.connect(isolated_database) as connection:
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

    # Registrar documento perteneciente al usuario A.
    file_id = generated_file_store.save_generated_file(
        account_email="usuario_a@example.com",
        file_name="documento_privado.docx",
        file_path="documento_privado.docx",
        file_type="docx",
        conversation_id="conversacion_001"
    )

    # El usuario B intenta recuperar el documento.
    result = generated_file_store.get_latest_generated_file(
        account_email="usuario_b@example.com",
        conversation_id="conversacion_001"
    )

    # No debe obtener documentos del usuario A.
    assert result is None

    # El propietario sí debe recuperar su documento.
    owner_result = generated_file_store.get_latest_generated_file(
        account_email="usuario_a@example.com",
        conversation_id="conversacion_001"
    )

    assert owner_result is not None
    assert owner_result["id"] == file_id


def test_recovery_isolates_conversations(isolated_database):

    # Crear tabla temporal con conversation_id.
    with sqlite3.connect(isolated_database) as connection:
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

    # Registrar un documento en la conversación A.
    file_a = generated_file_store.save_generated_file(
        account_email="usuario@example.com",
        file_name="documento_a.docx",
        file_path="documento_a.docx",
        file_type="docx",
        conversation_id="conversacion_A"
    )

    # Registrar otro documento en la conversación B.
    file_b = generated_file_store.save_generated_file(
        account_email="usuario@example.com",
        file_name="documento_b.docx",
        file_path="documento_b.docx",
        file_type="docx",
        conversation_id="conversacion_B"
    )

    # Recuperar el documento de la conversación A.
    result_a = generated_file_store.get_latest_generated_file(
        account_email="usuario@example.com",
        conversation_id="conversacion_A"
    )

    # Recuperar el documento de la conversación B.
    result_b = generated_file_store.get_latest_generated_file(
        account_email="usuario@example.com",
        conversation_id="conversacion_B"
    )

    # Cada conversación debe recuperar su propio documento.
    assert result_a is not None
    assert result_b is not None

    assert result_a["id"] == file_a
    assert result_b["id"] == file_b

    assert result_a["id"] != result_b["id"]


def test_recovery_empty_conversation(isolated_database):

    # Crear tabla temporal con conversation_id.
    with sqlite3.connect(isolated_database) as connection:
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

    # Buscar documentos en una conversación vacía.
    result = generated_file_store.get_latest_generated_file(
        account_email="usuario@example.com",
        conversation_id="conversacion_vacia"
    )

    # No debe devolver ningún documento.
    assert result is None


def test_recovery_without_conversation_column(isolated_database):

    # Crear una tabla antigua sin conversation_id.
    with sqlite3.connect(isolated_database) as connection:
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

    # La recuperación debe ser compatible con tablas antiguas.
    result = generated_file_store.get_latest_generated_file(
        account_email="usuario@example.com",
        conversation_id="conversacion_001"
    )

    # No debe provocar un error SQL.
    assert result is None


def test_recovery_same_second_order(isolated_database, monkeypatch):
    from uuid import UUID

    # Crear tabla temporal con la estructura actual.
    with sqlite3.connect(isolated_database) as connection:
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

    # UUID controlados para reproducir el error.
    ids = iter([
        UUID("ffffffff-ffff-4fff-8fff-ffffffffffff"),
        UUID("00000000-0000-4000-8000-000000000001")
    ])

    monkeypatch.setattr(
        generated_file_store,
        "uuid4",
        lambda: next(ids)
    )

    # Ambos documentos comparten el mismo segundo.
    monkeypatch.setattr(
        generated_file_store.time,
        "time",
        lambda: 1700000000.0
    )

    # Marcas de nanosegundos controladas y ordenadas.
    timestamps_ns = iter([
        1700000000000000001,
        1700000000000000002
    ])

    monkeypatch.setattr(
        generated_file_store.time,
        "time_ns",
        lambda: next(timestamps_ns)
    )


    first_id = generated_file_store.save_generated_file(
        account_email="usuario@example.com",
        file_name="primero.docx",
        file_path="primero.docx",
        file_type="docx",
        conversation_id="conversacion_001"
    )

    second_id = generated_file_store.save_generated_file(
        account_email="usuario@example.com",
        file_name="segundo.docx",
        file_path="segundo.docx",
        file_type="docx",
        conversation_id="conversacion_001"
    )

    result = generated_file_store.get_latest_generated_file(
        account_email="usuario@example.com",
        conversation_id="conversacion_001"
    )

    # Debe recuperar el segundo documento.
    assert result is not None
    assert result["id"] == second_id
    assert result["id"] != first_id


def test_recovery_exact_timestamp_tie(isolated_database, monkeypatch):
    from uuid import UUID

    # Crear tabla temporal con alta precisión.
    with sqlite3.connect(isolated_database) as connection:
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
                created_at_ns BIGINT,
                creation_order BIGINT
            )
            """
        )

        connection.execute(
            """
            CREATE TABLE generated_file_counters (
                counter_name TEXT PRIMARY KEY,
                last_value BIGINT NOT NULL
            )
            """
        )

        connection.commit()

    # UUID controlados: el primero es mayor que el segundo.
    ids = iter([
        UUID("ffffffff-ffff-4fff-8fff-ffffffffffff"),
        UUID("00000000-0000-4000-8000-000000000001")
    ])

    monkeypatch.setattr(
        generated_file_store,
        "uuid4",
        lambda: next(ids)
    )

    # Ambos documentos comparten exactamente la misma fecha.
    monkeypatch.setattr(
        generated_file_store.time,
        "time",
        lambda: 1700000000.0
    )

    monkeypatch.setattr(
        generated_file_store.time,
        "time_ns",
        lambda: 1700000000000000001
    )

    first_id = generated_file_store.save_generated_file(
        account_email="usuario@example.com",
        file_name="primero.docx",
        file_path="primero.docx",
        file_type="docx",
        conversation_id="conversacion_001"
    )

    second_id = generated_file_store.save_generated_file(
        account_email="usuario@example.com",
        file_name="segundo.docx",
        file_path="segundo.docx",
        file_type="docx",
        conversation_id="conversacion_001"
    )

    result = generated_file_store.get_latest_generated_file(
        account_email="usuario@example.com",
        conversation_id="conversacion_001"
    )

    # Debe recuperar el segundo documento.
    assert result is not None
    assert result["id"] == second_id
    assert result["id"] != first_id


def test_sqlite_creation_order_is_sequential(isolated_database):

    # Crear las tablas necesarias en SQLite temporal.
    with sqlite3.connect(isolated_database) as connection:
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
                created_at_ns BIGINT,
                creation_order BIGINT
            )
            """
        )

        connection.execute(
            """
            CREATE TABLE generated_file_counters (
                counter_name TEXT PRIMARY KEY,
                last_value BIGINT NOT NULL
            )
            """
        )
        connection.commit()

    # Registrar tres documentos consecutivos.
    for number in range(1, 4):
        generated_file_store.save_generated_file(
            account_email="usuario@example.com",
            file_name=f"documento_{number}.docx",
            file_path=f"documento_{number}.docx",
            file_type="docx",
            conversation_id="conversacion_001"
        )

    # Comprobar el orden asignado.
    with sqlite3.connect(isolated_database) as connection:
        rows = connection.execute(
            """
            SELECT creation_order
            FROM generated_files
            ORDER BY creation_order ASC
            """
        ).fetchall()

        assert [row[0] for row in rows] == [1, 2, 3]

        counter = connection.execute(
            """
            SELECT last_value
            FROM generated_file_counters
            WHERE counter_name = 'generated_files'
            """
        ).fetchone()

        assert counter is not None
        assert counter[0] == 3


def test_recovery_with_legacy_null_creation_order(isolated_database):

    # Preparar una tabla con el esquema actualizado.
    with sqlite3.connect(isolated_database) as connection:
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
                created_at_ns BIGINT,
                creation_order BIGINT
            )
            """
        )

        connection.execute(
            """
            CREATE TABLE generated_file_counters (
                counter_name TEXT PRIMARY KEY,
                last_value BIGINT NOT NULL
            )
            """
        )

        # Simular un documento antiguo sin numeracion secuencial.
        connection.execute(
            """
            INSERT INTO generated_files (
                id, account_email, file_name, file_path,
                file_type, created_at, conversation_id,
                created_at_ns, creation_order
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "legacy_document",
                "usuario@example.com",
                "antiguo.docx",
                "antiguo.docx",
                "docx",
                1700000000,
                "conversacion_001",
                1700000000000000000,
                None
            )
        )

        connection.commit()

    # Guardar un documento nuevo con numeracion secuencial.
    new_id = generated_file_store.save_generated_file(
        account_email="usuario@example.com",
        file_name="nuevo.docx",
        file_path="nuevo.docx",
        file_type="docx",
        conversation_id="conversacion_001"
    )

    # Recuperar el ultimo documento de la conversacion.
    result = generated_file_store.get_latest_generated_file(
        account_email="usuario@example.com",
        conversation_id="conversacion_001"
    )

    assert result is not None
    assert result["id"] == new_id
    assert result["id"] != "legacy_document"