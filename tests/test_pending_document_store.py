import sqlite3

from memory.pending_document_store import (
    save_pending_document,
    get_pending_document,
    delete_pending_document,
)


def test_save_and_retrieve_pending_document(isolated_database):
    session_key = "a" * 64
    account_email = "sofia@example.com"
    conversation_id = "conversation_001"
    original_message = "Elabora un documento sobre tus habilidades como IA"

    # Crear exclusivamente la tabla en la base SQLite temporal.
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

    # Guardar la solicitud original.
    save_pending_document(
        session_key,
        account_email,
        conversation_id,
        original_message,
    )

    # Recuperar la solicitud de la misma cuenta y conversación.
    pending = get_pending_document(
        session_key,
        account_email,
        conversation_id,
    )

    assert pending is not None
    assert pending["original_message"] == original_message
    assert pending["account_email"] == account_email
    assert pending["conversation_id"] == conversation_id


def test_pending_document_isolated_by_account(isolated_database):
    session_key = "b" * 64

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

    save_pending_document(
        session_key,
        "sofia@example.com",
        "conversation_001",
        "Elabora un documento sobre tus habilidades como IA",
    )

    pending = get_pending_document(
        session_key,
        "otra@example.com",
        "conversation_001",
    )

    assert pending is None


def test_delete_pending_document(isolated_database):
    session_key = "c" * 64
    account_email = "sofia@example.com"
    conversation_id = "conversation_001"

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

    save_pending_document(
        session_key,
        account_email,
        conversation_id,
        "Elabora un documento sobre tus habilidades como IA",
    )

    assert get_pending_document(
        session_key,
        account_email,
        conversation_id,
    ) is not None

    delete_pending_document(
        session_key,
        account_email,
        conversation_id,
    )

    assert get_pending_document(
        session_key,
        account_email,
        conversation_id,
    ) is None