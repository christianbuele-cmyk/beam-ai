from unittest.mock import Mock, patch

from agents import llm_agent


def test_gemini_failure_activates_grok():
    # Simular un error de Gemini.
    fake_gemini = Mock()
    fake_gemini.models.generate_content.side_effect = RuntimeError(
        "Gemini no disponible"
    )

    # Simular una respuesta correcta de Grok.
    fake_grok_response = "Respuesta recuperada desde Grok"

    with (
        patch.object(llm_agent, "gemini_client", fake_gemini),
        patch.object(
            llm_agent,
            "ask_grok",
            return_value=fake_grok_response
        ) as mock_grok,
    ):
        result = llm_agent.ask_llm(
            "Explica qué es la inteligencia artificial"
        )

    # Gemini debe haberse intentado una vez.
    fake_gemini.models.generate_content.assert_called_once()

    # Grok debe activarse después del fallo.
    mock_grok.assert_called_once()

    # El usuario debe recibir la respuesta recuperada.
    assert result == fake_grok_response

def test_both_ai_providers_fail():
    # Simular un fallo de Gemini.
    fake_gemini = Mock()
    fake_gemini.models.generate_content.side_effect = RuntimeError(
        "Gemini no disponible"
    )

    # Simular también un fallo de Grok.
    with (
        patch.object(llm_agent, "gemini_client", fake_gemini),
        patch.object(
            llm_agent,
            "ask_grok",
            side_effect=RuntimeError("Grok no disponible")
        ) as mock_grok,
    ):
        result = llm_agent.ask_llm(
            "Explica qué es la inteligencia artificial"
        )

    # Ambos proveedores deben haberse intentado.
    fake_gemini.models.generate_content.assert_called_once()
    mock_grok.assert_called_once()

    # Debe devolverse un error controlado.
    assert isinstance(result, str)
    assert "BRLOX AI no puede procesar tu consulta" in result

def test_empty_gemini_response_activates_grok():
    # Simular una respuesta vacía de Gemini.
    fake_gemini = Mock()
    fake_gemini.models.generate_content.return_value.text = ""

    # Preparar una respuesta simulada de Grok.
    fake_grok_response = "Respuesta recuperada desde Grok"

    with (
        patch.object(llm_agent, "gemini_client", fake_gemini),
        patch.object(
            llm_agent,
            "ask_grok",
            return_value=fake_grok_response
        ) as mock_grok,
    ):
        result = llm_agent.ask_llm(
            "Explica qué es la inteligencia artificial"
        )

    # Gemini debe haberse consultado.
    fake_gemini.models.generate_content.assert_called_once()

    # Una respuesta vacía debería activar Grok.
    mock_grok.assert_called_once()

    assert result == fake_grok_response


def test_document_mode_uses_grok_fallback():
    # Simular un fallo de Gemini.
    fake_gemini = Mock()
    fake_gemini.models.generate_content.side_effect = RuntimeError(
        "Gemini no disponible"
    )

    # Simular una respuesta de Grok.
    fake_grok_response = (
        "TITULO_DOCUMENTO: Inteligencia Artificial\n"
        "## Introducción\n"
        "La inteligencia artificial permite desarrollar "
        "sistemas capaces de realizar tareas complejas."
    )

    with (
        patch.object(llm_agent, "gemini_client", fake_gemini),
        patch.object(
            llm_agent,
            "ask_grok",
            return_value=fake_grok_response
        ) as mock_grok,
    ):
        result = llm_agent.ask_llm(
            "Crea un documento Word sobre inteligencia artificial",
            document_mode=True
        )

    # Comprobar que Gemini fue consultado.
    fake_gemini.models.generate_content.assert_called_once()

    # Comprobar que Grok recuperó la respuesta.
    mock_grok.assert_called_once()

    # Verificar que Grok recibió instrucciones de modo documento.
    prompt_sent = mock_grok.call_args.args[0]

    assert "No apliques el límite habitual de 150 palabras" in prompt_sent

    # Comprobar que se devuelve el contenido recuperado.
    assert result == fake_grok_response