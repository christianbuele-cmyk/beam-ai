import sqlite3

def test_temporary_sqlite_database(tmp_path):
    # Crear una base de datos exclusiva para esta prueba.
    test_db = tmp_path / "brlox_test.db"

    assert not test_db.exists()

    # Crear y utilizar SQLite temporal.
    with sqlite3.connect(test_db) as connection:
        connection.execute(
            """
            CREATE TABLE test_isolation (
                id INTEGER PRIMARY KEY,
                value TEXT NOT NULL
            )
            """
        )

        connection.execute(
            "INSERT INTO test_isolation (value) VALUES (?)",
            ("BRLOX TEST",)
        )

        connection.commit()

        result = connection.execute(
            "SELECT value FROM test_isolation"
        ).fetchone()

    assert result[0] == "BRLOX TEST"
    assert test_db.exists()

def test_isolated_database_connection(isolated_database):
    import database

    # La base temporal todavía no debe existir.
    assert not isolated_database.exists()

    # Utilizar la conexión redirigida por pytest.
    with database.get_db_connection() as connection:
        connection.execute(
            """
            CREATE TABLE isolation_check (
                id INTEGER PRIMARY KEY,
                value TEXT NOT NULL
            )
            """
        )

        connection.execute(
            "INSERT INTO isolation_check (value) VALUES (?)",
            ("BRLOX ISOLATED",)
        )

        connection.commit()

        result = connection.execute(
            "SELECT value FROM isolation_check"
        ).fetchone()

    assert result["value"] == "BRLOX ISOLATED"
    assert isolated_database.exists()

def test_app_import_preconditions(isolated_database):
    import os
    import sys
    import database

    # La aplicación no debe estar importada previamente.
    assert "app" not in sys.modules

    # PostgreSQL debe permanecer desactivado.
    assert "DATABASE_URL" not in os.environ

    # No deben utilizarse credenciales reales.
    assert os.environ["PYTHON_DOTENV_DISABLED"] == "1"
    assert os.environ["GEMINI_API_KEY"] == "test-gemini"
    assert os.environ["XAI_API_KEY"] == "test-grok"

    # Comprobar que la conexión apunta a SQLite temporal.
    with database.get_db_connection() as connection:
        database_file = connection.execute(
            "PRAGMA database_list"
        ).fetchone()[2]

    assert database_file == str(isolated_database)

def test_memory_modules_use_isolated_database(isolated_database):
    import sys
    import database

    modules_to_check = [
        "memory.memory_store",
        "memory.generated_file_store",
        "memory.reminder_store",
        "memory.pending_reminder_store",
    ]

    for module_name in modules_to_check:
        module = sys.modules.get(module_name)

        # Comprobar los módulos que ya están cargados.
        if module is not None:
            assert (
                module.get_db_connection
                is database.get_db_connection
            )

    # Verificar la conexión centralizada.
    with database.get_db_connection() as connection:
        database_file = connection.execute(
            "PRAGMA database_list"
        ).fetchone()[2]

    assert database_file == str(isolated_database)

def test_fastapi_import_uses_isolated_database(isolated_database):
    import importlib
    import os
    import sys
    import database

    # Comprobar las condiciones antes de importar FastAPI.
    assert "app" not in sys.modules
    assert "DATABASE_URL" not in os.environ
    assert os.environ["PYTHON_DOTENV_DISABLED"] == "1"

    # La conexión debe apuntar a SQLite temporal.
    with database.get_db_connection() as connection:
        database_file = connection.execute(
            "PRAGMA database_list"
        ).fetchone()[2]

    assert database_file == str(isolated_database)

    # Comprobar las conexiones de los módulos ya cargados.
    modules_to_check = [
        "auth.session_store",
        "memory.memory_store",
        "memory.generated_file_store",
        "memory.reminder_store",
        "memory.pending_reminder_store",
    ]

    for module_name in modules_to_check:
        module = sys.modules.get(module_name)

        if module is not None:
            assert (
                module.get_db_connection
                is database.get_db_connection
            )

    # Importar FastAPI después de activar el aislamiento.
    brlox_app = importlib.import_module("app")

    assert brlox_app.app is not None

    # Comprobar que la inicialización creó las tablas esperadas.
    with database.get_db_connection() as connection:
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }

    assert "accounts" in tables
    assert "auth_sessions" in tables
    assert "generated_files" in tables


def test_download_without_authentication(isolated_database):
    import importlib
    import sys
    from fastapi.testclient import TestClient

    # Evitar reutilizar una aplicación importada anteriormente.
    assert "app" not in sys.modules

    # Importar FastAPI con SQLite temporal ya configurado.
    brlox_app = importlib.import_module("app")

    # Crear cliente HTTP sin autenticación.
    with TestClient(brlox_app.app) as client:
        file_id = "a" * 32

        response = client.get(
            f"/files/download/{file_id}"
        )

    # Una descarga anónima debe ser rechazada.
    assert response.status_code == 401


def test_generated_file_owner_isolation(isolated_database):
    import database
    from memory.generated_file_store import (
        save_generated_file,
        get_generated_file,
    )

    # Crear la tabla en SQLite temporal.
    with database.get_db_connection() as connection:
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

    # Registrar un documento ficticio del usuario A.
    file_id = save_generated_file(
        account_email="usuario_a@example.com",
        file_name="documento_prueba.docx",
        file_path="archivo_ficticio.docx",
        file_type="docx",
    )

    # El propietario debe poder recuperar su registro.
    owner_file = get_generated_file(
        file_id,
        "usuario_a@example.com"
    )

    assert owner_file is not None
    assert owner_file["account_email"] == "usuario_a@example.com"

    # Otro usuario no debe poder recuperar ese registro.
    other_user_file = get_generated_file(
        file_id,
        "usuario_b@example.com"
    )

    assert other_user_file is None


def test_download_other_user_file_returns_404(isolated_database):
    import importlib
    import secrets
    import sys

    from fastapi.testclient import TestClient

    # No reutilizar una aplicación importada anteriormente.
    assert "app" not in sys.modules

    # Importar FastAPI con SQLite temporal.
    brlox_app = importlib.import_module("app")

    from auth.session_store import create_auth_session
    from memory.generated_file_store import save_generated_file

    # Registrar un documento ficticio del usuario A.
    file_id = save_generated_file(
        account_email="usuario_a@example.com",
        file_name="documento_prueba.docx",
        file_path="archivo_ficticio.docx",
        file_type="docx",
    )

    # Crear una sesión válida para el usuario B.
    session_id = secrets.token_urlsafe(32)

    auth_token = create_auth_session(
        account_email="usuario_b@example.com",
        session_id=session_id,
    )

    # Simular la cookie de autenticación del usuario B.
    with TestClient(brlox_app.app) as client:
        client.cookies.set(
            "beam_session",
            f"auth:{auth_token}",
        )

        response = client.get(
            f"/files/download/{file_id}"
        )

    # El usuario B no debe acceder al documento del usuario A.
    assert response.status_code == 404


def test_owner_can_download_file(isolated_database, tmp_path, monkeypatch):
    import importlib
    import secrets
    import sys

    from fastapi.testclient import TestClient

    # Evitar reutilizar una aplicación importada anteriormente.
    assert "app" not in sys.modules

    # Importar FastAPI con SQLite temporal.
    brlox_app = importlib.import_module("app")

    from auth.session_store import create_auth_session
    from memory.generated_file_store import save_generated_file

    # Crear un directorio temporal para los archivos.
    test_files_dir = tmp_path / "generated_files"
    test_files_dir.mkdir()

    # Sustituir temporalmente el directorio permitido.
    monkeypatch.setattr(
        brlox_app,
        "GENERATED_FILES_DIR",
        test_files_dir
    )

    # Crear un archivo ficticio dentro del directorio temporal.
    test_file = test_files_dir / "documento_prueba.txt"
    test_file.write_text(
        "Contenido de prueba BRLOX AI",
        encoding="utf-8"
    )

    # Registrar el archivo a nombre del usuario A.
    file_id = save_generated_file(
        account_email="usuario_a@example.com",
        file_name="documento_prueba.txt",
        file_path=str(test_file),
        file_type="txt",
    )

    # Crear una sesión autenticada para el propietario.
    session_id = secrets.token_urlsafe(32)

    auth_token = create_auth_session(
        account_email="usuario_a@example.com",
        session_id=session_id,
    )

    # Solicitar la descarga como propietario.
    with TestClient(brlox_app.app) as client:
        client.cookies.set(
            "beam_session",
            f"auth:{auth_token}",
        )

        response = client.get(
            f"/files/download/{file_id}"
        )

    # Verificar que se descarga el contenido correcto.
    assert response.status_code == 200
    assert response.content == b"Contenido de prueba BRLOX AI"
    assert response.headers["cache-control"] == "no-store"


def test_invalid_file_ids_return_404(isolated_database):
    import importlib
    import secrets
    import sys

    from fastapi.testclient import TestClient
    from auth.session_store import create_auth_session

    # Evitar reutilizar una aplicación anterior.
    assert "app" not in sys.modules

    # Importar FastAPI con SQLite temporal.
    brlox_app = importlib.import_module("app")

    # Crear una sesión autenticada ficticia.
    session_id = secrets.token_urlsafe(32)

    auth_token = create_auth_session(
        account_email="usuario_a@example.com",
        session_id=session_id,
    )

    # Identificadores incorrectos.
    invalid_ids = [
        "abc123",
        "a" * 31,
        "a" * 33,
        "g" * 32,
        "A" * 32,
        "1234-invalid-id",
    ]

    with TestClient(brlox_app.app) as client:
        client.cookies.set(
            "beam_session",
            f"auth:{auth_token}",
        )

        for file_id in invalid_ids:
            response = client.get(
                f"/files/download/{file_id}"
            )

            assert response.status_code == 404


def test_download_outside_allowed_directory_returns_404(
    isolated_database, tmp_path, monkeypatch
):
    import importlib
    import secrets
    import sys

    from fastapi.testclient import TestClient

    # Evitar reutilizar una aplicación anterior.
    assert "app" not in sys.modules

    # Importar FastAPI con SQLite temporal.
    brlox_app = importlib.import_module("app")

    from auth.session_store import create_auth_session
    from memory.generated_file_store import save_generated_file

    # Crear dos directorios temporales independientes.
    allowed_dir = tmp_path / "generated_files"
    outside_dir = tmp_path / "outside_files"

    allowed_dir.mkdir()
    outside_dir.mkdir()

    # Configurar el directorio autorizado temporal.
    monkeypatch.setattr(
        brlox_app,
        "GENERATED_FILES_DIR",
        allowed_dir
    )

    # Crear un archivo fuera del directorio autorizado.
    outside_file = outside_dir / "documento_privado.txt"
    outside_file.write_text(
        "Contenido privado de prueba",
        encoding="utf-8"
    )

    # Registrar el archivo a nombre del usuario A.
    file_id = save_generated_file(
        account_email="usuario_a@example.com",
        file_name="documento_privado.txt",
        file_path=str(outside_file),
        file_type="txt",
    )

    # Crear una sesión autenticada para el propietario.
    session_id = secrets.token_urlsafe(32)

    auth_token = create_auth_session(
        account_email="usuario_a@example.com",
        session_id=session_id,
    )

    # Intentar descargar el archivo externo.
    with TestClient(brlox_app.app) as client:
        client.cookies.set(
            "beam_session",
            f"auth:{auth_token}",
        )

        response = client.get(
            f"/files/download/{file_id}"
        )

    # El archivo externo debe quedar bloqueado.
    assert response.status_code == 404


def test_owner_can_download_real_word(
    isolated_database,
    tmp_path,
    monkeypatch
):
    import importlib
    import secrets
    import sys
    from io import BytesIO

    from fastapi.testclient import TestClient
    from docx import Document

    from tools.document_generator import generate_word

    # Evitar reutilizar una aplicacion importada anteriormente.
    assert "app" not in sys.modules

    # Importar FastAPI con SQLite temporal.
    brlox_app = importlib.import_module("app")

    from auth.session_store import create_auth_session
    from memory.generated_file_store import save_generated_file

    # Crear un directorio temporal autorizado.
    test_files_dir = tmp_path / "generated_files"
    test_files_dir.mkdir()

    monkeypatch.setattr(
        brlox_app,
        "GENERATED_FILES_DIR",
        test_files_dir
    )

    # Generar un documento Word real.
    file_path = generate_word(
        "Informe de descarga",
        "## Resumen ejecutivo\nDocumento de prueba.",
        str(test_files_dir)
    )

    # Registrar el documento para su propietario.
    file_id = save_generated_file(
        account_email="usuario_a@example.com",
        file_name="informe_descarga.docx",
        file_path=str(file_path),
        file_type="docx"
    )

    # Crear una sesion autenticada.
    session_id = secrets.token_urlsafe(32)

    auth_token = create_auth_session(
        account_email="usuario_a@example.com",
        session_id=session_id
    )

    # Descargar el DOCX mediante FastAPI.
    with TestClient(brlox_app.app) as client:
        client.cookies.set(
            "beam_session",
            f"auth:{auth_token}"
        )

        response = client.get(
            f"/files/download/{file_id}"
        )

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"

    # Comprobar que los bytes descargados son un Word valido.
    document = Document(BytesIO(response.content))

    paragraphs = [
        paragraph.text
        for paragraph in document.paragraphs
    ]

    assert "Informe de descarga" in paragraphs
    assert "Resumen ejecutivo" in paragraphs
    assert "Documento de prueba." in paragraphs
