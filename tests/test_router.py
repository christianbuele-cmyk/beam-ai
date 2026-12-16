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
        conversation_id=""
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