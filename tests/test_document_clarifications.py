import sqlite3

from agents.document_agent import DocumentAgent
import agents.document_agent as document_agent_module

from memory.pending_document_store import get_pending_document


def test_document_agent_requests_missing_topic(
    isolated_database,
    monkeypatch,
):
    session_key = "a" * 64
    account_email = "sofia@example.com"
    conversation_id = "conversation_001"
    original_message = "Créame un documento Word"

    # Crear la tabla en SQLite temporal.
    with sqlite3.connect(isolated_database) as connection:
        connection.execute(
            """
            CREATE TABLE pending_document_clarifications (
                session_key TEXT PRIMARY KEY,
                account_email TEXT NOT NULL,
                conversation_id TEXT NOT NULL,
                original_message TEXT NOT NULL,
                created_at INTEGER NOT NULL,
                expires_at INTEGER NOT NULL
            )
            """
        )

    # La solicitud incompleta no debe generar un documento.
    # Impedir llamadas reales a Gemini o Grok.
    def forbidden_ask_llm(*args, **kwargs):
        raise AssertionError(
            "No debe llamarse a la IA antes de solicitar el tema."
        )

    monkeypatch.setattr(
        document_agent_module,
        "ask_llm",
        forbidden_ask_llm,
    )
    def forbidden_generate_word(*args, **kwargs):
        raise AssertionError(
            "No debe generarse un Word antes de la aclaración."
        )

    monkeypatch.setattr(
        document_agent_module,
        "generate_word",
        forbidden_generate_word,
    )

    agent = DocumentAgent()

    result = agent.process(
        message=original_message,
        account_email=account_email,
        conversation_id=conversation_id,
        session_key=session_key,
    )

    # Debe solicitar información adicional.
    assert result["file"] is None
    assert "tema" in result["assistant"].lower()

    # La solicitud original debe quedar guardada.
    pending = get_pending_document(
        session_key,
        account_email,
        conversation_id,
    )

    assert pending is not None
    assert pending["original_message"] == original_message

def test_document_agent_resolves_pending_topic(
    isolated_database,
    tmp_path,
    monkeypatch,
):
    from memory.pending_document_store import save_pending_document

    session_key = "b" * 64
    account_email = "sofia@example.com"
    conversation_id = "conversation_002"

    original_message = "Créame un documento Word"
    user_answer = "Sobre inteligencia artificial aplicada a la banca"

    # Preparar la tabla de solicitudes pendientes.
    with sqlite3.connect(isolated_database) as connection:
        connection.execute(
            """
            CREATE TABLE pending_document_clarifications (
                session_key TEXT PRIMARY KEY,
                account_email TEXT NOT NULL,
                conversation_id TEXT NOT NULL,
                original_message TEXT NOT NULL,
                created_at INTEGER NOT NULL,
                expires_at INTEGER NOT NULL
            )
            """
        )

    # Preparar la tabla de archivos generados en SQLite temporal.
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

    save_pending_document(
        session_key,
        account_email,
        conversation_id,
        original_message,
    )

    captured_prompts = []

    def fake_ask_llm(prompt, **kwargs):
        captured_prompts.append(prompt)
        return (
            "TITULO_DOCUMENTO: Inteligencia artificial en banca\n"
            "## Introducción\n"
            "Contenido de prueba."
        )

    monkeypatch.setattr(
        document_agent_module,
        "ask_llm",
        fake_ask_llm,
    )

    def fake_generate_word(title, content, output_dir):
        file_path = tmp_path / "documento_aclarado.docx"
        file_path.write_bytes(b"Documento de prueba")
        return str(file_path)

    monkeypatch.setattr(
        document_agent_module,
        "generate_word",
        fake_generate_word,
    )

    agent = DocumentAgent()
    agent.output_dir = tmp_path

    result = agent.process(
        message=user_answer,
        account_email=account_email,
        conversation_id=conversation_id,
        session_key=session_key,
    )

    assert result["file"] is not None
    assert captured_prompts
    assert original_message in captured_prompts[0]
    assert user_answer in captured_prompts[0]

    pending = get_pending_document(
        session_key,
        account_email,
        conversation_id,
    )

    assert pending is None