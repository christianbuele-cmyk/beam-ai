import os

# Impedir que python-dotenv cargue credenciales reales.
os.environ["PYTHON_DOTENV_DISABLED"] = "1"

# Utilizar exclusivamente credenciales ficticias.
os.environ["GEMINI_API_KEY"] = "test-gemini"
os.environ["XAI_API_KEY"] = "test-grok"

# Impedir que DATABASE_URL apunte a PostgreSQL.
os.environ.pop("DATABASE_URL", None)

import sqlite3
import pytest


@pytest.fixture
def isolated_database(tmp_path, monkeypatch):
    # Base SQLite temporal exclusiva para cada prueba.
    test_db = tmp_path / "brlox_isolated.db"

    # Garantizar que no se utilice PostgreSQL.
    monkeypatch.delenv("DATABASE_URL", raising=False)

    # Redirigir las conexiones a SQLite temporal.
    def isolated_connection():
        connection = sqlite3.connect(test_db)
        connection.row_factory = sqlite3.Row
        return connection

    # Sustituir la conexión centralizada.
    import database
    import sys

    monkeypatch.setattr(
        database,
        "get_db_connection",
        isolated_connection
    )

    # Actualizar también los módulos que ya están importados.
    modules_with_database = [
        "auth.session_store",
        "memory.memory_store",
        "memory.generated_file_store",
        "memory.reminder_store",
        "memory.pending_reminder_store",
        "memory.pending_document_store",
    ]

    for module_name in modules_with_database:
        module = sys.modules.get(module_name)

        if module is not None:
            monkeypatch.setattr(
                module,
                "get_db_connection",
                isolated_connection
            )

    yield test_db

    # Evitar reutilizar la aplicacion entre pruebas.
    sys.modules.pop("app", None)
