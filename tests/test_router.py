import os
from unittest.mock import Mock

os.environ["GEMINI_API_KEY"] = "test-gemini"
os.environ["XAI_API_KEY"] = "test-grok"
os.environ.pop("DATABASE_URL", None)

from agents.router import Router


def test_word_request_uses_document_agent():
    # Crear Router sin inicializar agentes reales.
    router = Router.__new__(Router)

    # Simular los agentes.
    router.document_agent = Mock()
    router.assistant = Mock()
    router.reminder = Mock()
    router.web_agent = Mock()
    router.calculator = Mock()

    router.document_agent.process.return_value = {
        "assistant": "Documento generado",
        "file": {"name": "prueba.docx"}
    }

    user_message = "BRLOX, crea un documento Word sobre inteligencia artificial"

    # Simular un mensaje con instrucciones internas de idioma.
    message = (
        "Responde en español.\n"
        + user_message
    )

    result = router.process(
        message=message,
        session_key="test_session",
        account_email="test@example.com",
        user_message=user_message
    )

    # Comprobar que se utiliza el mensaje original.
    router.document_agent.process.assert_called_once_with(
        user_message,
        "test@example.com",
        conversation_id="",
        session_key="test_session"
    )

    # Comprobar que no interviene el asistente conversacional.
    router.assistant.process.assert_not_called()

    assert result["assistant"] == "Documento generado"
    assert result["file"]["name"] == "prueba.docx"

def test_normal_question_uses_assistant():
    # Crear Router sin inicializar agentes reales.
    router = Router.__new__(Router)

    # Simular los agentes.
    router.document_agent = Mock()
    router.assistant = Mock()
    router.reminder = Mock()
    router.web_agent = Mock()
    router.calculator = Mock()

    router.assistant.process.return_value = "La IA tiene muchas ventajas."
    router.reminder.has_pending_clarification.return_value = False

    user_message = "¿Qué ventajas tiene la inteligencia artificial?"

    result = router.process(
        message=user_message,
        session_key="test_session",
        account_email="test@example.com",
        user_message=user_message
    )

    # Debe responder el asistente conversacional.
    router.assistant.process.assert_called_once()

    # No debe generar documentos.
    router.document_agent.process.assert_not_called()

    assert result == "La IA tiene muchas ventajas."


def test_word_mention_does_not_generate_document():
    # Crear Router sin inicializar agentes reales.
    router = Router.__new__(Router)

    # Simular los agentes.
    router.document_agent = Mock()
    router.assistant = Mock()
    router.reminder = Mock()
    router.web_agent = Mock()
    router.calculator = Mock()

    router.assistant.process.return_value = (
        "Microsoft Word es un procesador de textos."
    )
    router.reminder.has_pending_clarification.return_value = False

    user_message = "¿Qué ventajas tiene Microsoft Word?"

    result = router.process(
        message=user_message,
        session_key="test_session",
        account_email="test@example.com",
        user_message=user_message
    )

    # La pregunta debe llegar al asistente conversacional.
    router.assistant.process.assert_called_once()

    # No debe generarse ningún documento.
    router.document_agent.process.assert_not_called()

    assert result == "Microsoft Word es un procesador de textos."


def test_word_request_without_authentication():
    # Crear Router sin inicializar agentes reales.
    router = Router.__new__(Router)

    router.document_agent = Mock()
    router.assistant = Mock()
    router.reminder = Mock()
    router.web_agent = Mock()
    router.calculator = Mock()

    router.assistant.process.return_value = "Debes iniciar sesión."
    router.reminder.has_pending_clarification.return_value = False

    user_message = "BRLOX, crea un documento Word sobre inteligencia artificial"

    result = router.process(
        message=user_message,
        session_key="test_session",
        account_email="",
        user_message=user_message
    )

    # No debe generar documentos sin una cuenta autenticada.
    router.document_agent.process.assert_not_called()

    assert result == "Debes iniciar sesión."


def test_english_word_request():
    router = Router.__new__(Router)

    router.document_agent = Mock()
    router.assistant = Mock()
    router.reminder = Mock()
    router.web_agent = Mock()
    router.calculator = Mock()

    user_message = "Create a Word document about artificial intelligence"

    router.document_agent.process.return_value = {
        "assistant": "Document created",
        "file": {"name": "document.docx"}
    }

    result = router.process(
        message=user_message,
        session_key="test_session",
        account_email="test@example.com",
        user_message=user_message
    )

    router.document_agent.process.assert_called_once_with(
        user_message,
        "test@example.com",
        conversation_id=""
    )
    router.assistant.process.assert_not_called()

    assert result["file"]["name"] == "document.docx"


def test_french_word_request():
    router = Router.__new__(Router)

    router.document_agent = Mock()
    router.assistant = Mock()
    router.reminder = Mock()
    router.web_agent = Mock()
    router.calculator = Mock()

    user_message = "Crée un document Word sur l'intelligence artificielle"

    router.document_agent.process.return_value = {
        "assistant": "Document créé",
        "file": {"name": "document.docx"}
    }

    result = router.process(
        message=user_message,
        session_key="test_session",
        account_email="test@example.com",
        user_message=user_message
    )

    router.document_agent.process.assert_called_once_with(
        user_message,
        "test@example.com",
        conversation_id=""
    )
    router.assistant.process.assert_not_called()

    assert result["file"]["name"] == "document.docx"


def test_word_recovery_uses_existing_document(monkeypatch, tmp_path):
    import agents.router as router_module

    # Crear Router sin inicializar agentes reales.
    router = Router.__new__(Router)

    router.document_agent = Mock()
    router.assistant = Mock()
    router.reminder = Mock()
    router.web_agent = Mock()
    router.calculator = Mock()

    # Crear un directorio temporal para la prueba.
    test_files_dir = tmp_path / "generated_files"
    test_files_dir.mkdir()

    # Crear un documento ficticio dentro del directorio temporal.
    test_file = test_files_dir / "informe_anterior.docx"
    test_file.write_bytes(b"Documento de prueba BRLOX AI")

    # Utilizar exclusivamente el directorio temporal autorizado.
    router.generated_files_dir = test_files_dir

    # Simular un documento previamente generado.
    file_record = {
        "id": "a" * 32,
        "account_email": "test@example.com",
        "file_name": "informe_anterior.docx",
        "file_path": str(test_file),
        "file_type": "docx",
        "conversation_id": "conversacion_001"
    }

    # Evitar consultas reales a la base de datos.
    recovery_mock = Mock(return_value=file_record)

    monkeypatch.setattr(
        router_module,
        "get_latest_generated_file",
        recovery_mock
    )

    user_message = "BRLOX, recupera el último Word de esta conversación"

    result = router.process(
        message=user_message,
        session_key="test_session",
        account_email="test@example.com",
        conversation_id="conversacion_001",
        user_message=user_message
    )

    # Verificar que se busca por usuario y conversación.
    recovery_mock.assert_called_once_with(
        account_email="test@example.com",
        conversation_id="conversacion_001"
    )

    # No debe generarse un documento nuevo.
    router.document_agent.process.assert_not_called()

    # Comprobar que se devuelve el documento existente.
    assert result["file"]["id"] == "a" * 32
    assert result["file"]["name"] == "informe_anterior.docx"
    assert result["file"]["download_url"] == (
        "/files/download/" + "a" * 32
    )


def test_word_recovery_missing_file(monkeypatch, tmp_path):
    import agents.router as router_module

    # Crear Router sin inicializar agentes reales.
    router = Router.__new__(Router)

    router.document_agent = Mock()
    router.assistant = Mock()
    router.reminder = Mock()
    router.web_agent = Mock()
    router.calculator = Mock()

    # Crear un directorio temporal autorizado.
    test_files_dir = tmp_path / "generated_files"
    test_files_dir.mkdir()

    router.generated_files_dir = test_files_dir

    # Simular un registro cuyo archivo físico no existe.
    missing_file = test_files_dir / "documento_eliminado.docx"

    file_record = {
        "id": "b" * 32,
        "account_email": "test@example.com",
        "file_name": "documento_eliminado.docx",
        "file_path": str(missing_file),
        "file_type": "docx",
        "conversation_id": "conversacion_001"
    }

    # Simular la recuperación sin consultar la base real.
    recovery_mock = Mock(return_value=file_record)

    monkeypatch.setattr(
        router_module,
        "get_latest_generated_file",
        recovery_mock
    )

    user_message = "BRLOX, recupera el último Word de esta conversación"

    result = router.process(
        message=user_message,
        session_key="test_session",
        account_email="test@example.com",
        conversation_id="conversacion_001",
        user_message=user_message
    )

    # La consulta debe estar limitada al usuario y conversación.
    recovery_mock.assert_called_once_with(
        account_email="test@example.com",
        conversation_id="conversacion_001"
    )

    # No debe generar otro documento.
    router.document_agent.process.assert_not_called()

    # No debe ofrecer un enlace a un archivo inexistente.
    assert result["file"] is None
    assert "no está disponible" in result["assistant"]


def test_word_recovery_without_account(monkeypatch):
    import agents.router as router_module

    # Crear Router sin inicializar agentes reales.
    router = Router.__new__(Router)

    router.document_agent = Mock()
    router.assistant = Mock()
    router.reminder = Mock()
    router.web_agent = Mock()
    router.calculator = Mock()

    # Simular la recuperación para impedir consultas reales.
    recovery_mock = Mock()

    monkeypatch.setattr(
        router_module,
        "get_latest_generated_file",
        recovery_mock
    )

    user_message = "BRLOX, recupera el último Word de esta conversación"

    result = router.process(
        message=user_message,
        session_key="test_session",
        account_email="",
        conversation_id="conversacion_001",
        user_message=user_message
    )

    # No debe consultar documentos sin cuenta.
    recovery_mock.assert_not_called()

    # No debe generar documentos.
    router.document_agent.process.assert_not_called()

    # Debe rechazar la recuperación.
    assert result["file"] is None
    assert "sesión y conversación válidas" in result["assistant"]


def test_word_recovery_rejects_outside_file(monkeypatch, tmp_path):
    import agents.router as router_module

    # Crear Router sin inicializar agentes reales.
    router = Router.__new__(Router)

    router.document_agent = Mock()
    router.assistant = Mock()
    router.reminder = Mock()
    router.web_agent = Mock()
    router.calculator = Mock()

    # Crear directorios temporales independientes.
    allowed_dir = tmp_path / "generated_files"
    outside_dir = tmp_path / "outside_files"

    allowed_dir.mkdir()
    outside_dir.mkdir()

    router.generated_files_dir = allowed_dir

    # Crear un archivo existente fuera del directorio autorizado.
    outside_file = outside_dir / "documento_privado.docx"
    outside_file.write_bytes(b"Documento privado de prueba")

    # Simular un registro que apunta al archivo externo.
    file_record = {
        "id": "c" * 32,
        "account_email": "test@example.com",
        "file_name": "documento_privado.docx",
        "file_path": str(outside_file),
        "file_type": "docx",
        "conversation_id": "conversacion_001"
    }

    # Simular la recuperación sin consultar PostgreSQL.
    recovery_mock = Mock(return_value=file_record)

    monkeypatch.setattr(
        router_module,
        "get_latest_generated_file",
        recovery_mock
    )

    user_message = "BRLOX, recupera el último Word de esta conversación"

    result = router.process(
        message=user_message,
        session_key="test_session",
        account_email="test@example.com",
        conversation_id="conversacion_001",
        user_message=user_message
    )

    # Verificar el aislamiento por usuario y conversación.
    recovery_mock.assert_called_once_with(
        account_email="test@example.com",
        conversation_id="conversacion_001"
    )

    # No debe generar otro documento.
    router.document_agent.process.assert_not_called()

    # No debe ofrecer un enlace a un archivo externo.
    assert result["file"] is None
    assert "no está disponible" in result["assistant"]


def test_word_recovery_without_conversation(monkeypatch):
    import agents.router as router_module

    # Crear Router sin inicializar agentes reales.
    router = Router.__new__(Router)

    router.document_agent = Mock()
    router.assistant = Mock()
    router.reminder = Mock()
    router.web_agent = Mock()
    router.calculator = Mock()

    # Impedir consultas reales a la base de datos.
    recovery_mock = Mock()

    monkeypatch.setattr(
        router_module,
        "get_latest_generated_file",
        recovery_mock
    )

    user_message = "BRLOX, recupera el último Word de esta conversación"

    result = router.process(
        message=user_message,
        session_key="test_session",
        account_email="test@example.com",
        conversation_id="",
        user_message=user_message
    )

    # No debe consultar documentos sin conversación.
    recovery_mock.assert_not_called()

    # No debe generar otro documento.
    router.document_agent.process.assert_not_called()

    # Debe rechazar la recuperación.
    assert result["file"] is None
    assert "sesión y conversación válidas" in result["assistant"]


def test_word_recovery_empty_conversation(monkeypatch):
    import agents.router as router_module

    # Crear Router sin inicializar agentes reales.
    router = Router.__new__(Router)

    router.document_agent = Mock()
    router.assistant = Mock()
    router.reminder = Mock()
    router.web_agent = Mock()
    router.calculator = Mock()

    # Simular una conversación sin documentos.
    recovery_mock = Mock(return_value=None)

    monkeypatch.setattr(
        router_module,
        "get_latest_generated_file",
        recovery_mock
    )

    user_message = "BRLOX, recupera el último Word de esta conversación"

    result = router.process(
        message=user_message,
        session_key="test_session",
        account_email="test@example.com",
        conversation_id="conversacion_vacia",
        user_message=user_message
    )

    # Debe buscar documentos en la conversación indicada.
    recovery_mock.assert_called_once_with(
        account_email="test@example.com",
        conversation_id="conversacion_vacia"
    )

    # No debe generar otro documento.
    router.document_agent.process.assert_not_called()

    # Debe informar de que no hay documentos.
    assert result["file"] is None
    assert "No he encontrado documentos Word" in result["assistant"]