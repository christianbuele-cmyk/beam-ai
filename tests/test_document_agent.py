import sqlite3

from agents.document_agent import DocumentAgent
import agents.document_agent as document_agent_module


def test_document_agent_generates_and_registers_word(
    isolated_database,
    tmp_path,
    monkeypatch
):
    # Preparar la tabla documental en SQLite temporal.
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

    # Capturar las instrucciones enviadas a la IA.
    captured_prompts = []

    def fake_ask_llm(prompt, **kwargs):
        captured_prompts.append(prompt)

        return (
            "TITULO_DOCUMENTO: Informe de prueba\n"
            "## Resumen\n"
            "Contenido de prueba."
        )

    monkeypatch.setattr(
        document_agent_module,
        "ask_llm",
        fake_ask_llm
    )

    # Simular la generacion del archivo Word.
    def fake_generate_word(title, content, output_dir):
        assert title == "Informe de prueba"
        assert "TITULO_DOCUMENTO:" not in content

        file_path = tmp_path / "documento_prueba.docx"
        file_path.write_bytes(b"Documento de prueba")
        return str(file_path)

    monkeypatch.setattr(
        document_agent_module,
        "generate_word",
        fake_generate_word
    )

    agent = DocumentAgent()
    agent.output_dir = tmp_path

    result = agent.process(
        message="Genera un informe Word",
        account_email="usuario@example.com",
        conversation_id="conversacion_001"
    )


    # Comprobar la respuesta del agente.
    assert result["file"] is not None

    file_id = result["file"]["id"]

    assert result["file"]["download_url"] == (
        f"/files/download/{file_id}"
    )

    # Comprobar el registro en SQLite temporal.
    with sqlite3.connect(isolated_database) as connection:
        row = connection.execute(
            """
            SELECT account_email, conversation_id, creation_order
            FROM generated_files
            WHERE id = ?
            """,
            (file_id,)
        ).fetchone()

    assert row is not None
    assert row[0] == "usuario@example.com"
    assert row[1] == "conversacion_001"
    assert row[2] == 1
    # Verificar las instrucciones del resumen ejecutivo adaptable.
    assert len(captured_prompts) == 1

    prompt = captured_prompts[0].lower()

    assert "resumen ejecutivo" in prompt
    assert "cuando ayude" in prompt
    assert "sin inventar" in prompt
    assert "sin duplicarlo" in prompt
    assert "omitirlo" in prompt

    # Mantener la prohibicion de publicidad automatica.
    assert "no incluyas brlox ai como marca" in prompt
    # Verificar las instrucciones de calidad profesional.
    assert "profundidad proporcional" in prompt
    assert "explicaciones concretas" in prompt
    assert "evita repetir ideas" in prompt
    assert "fuentes identificables" in prompt
    assert "no inventes autores" in prompt
    assert "informacion de relleno" in prompt or "información de relleno" in prompt

    # Verificar las instrucciones de listas Markdown.
    assert "listas markdown con guion" in prompt
    assert "listas markdown numeradas" in prompt
    assert "titulos y subapartados con ## o ###" in prompt
    assert "reserva ese formato" in prompt


def test_document_agent_uses_neutral_default_title(
    isolated_database,
    tmp_path,
    monkeypatch
):
    # Preparar las tablas en SQLite temporal.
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

    # Simular una respuesta sin titulo personalizado.
    monkeypatch.setattr(
        document_agent_module,
        "ask_llm",
        lambda *args, **kwargs: (
            "## Resumen\n"
            "Contenido de prueba."
        )
    )

    # Verificar el titulo recibido por el generador.
    def fake_generate_word(title, content, output_dir):
        assert title == "Documento"
        assert "BRLOX AI" not in title

        file_path = tmp_path / "documento_neutral.docx"
        file_path.write_bytes(b"Documento de prueba")
        return str(file_path)

    monkeypatch.setattr(
        document_agent_module,
        "generate_word",
        fake_generate_word
    )

    agent = DocumentAgent()
    agent.output_dir = tmp_path

    result = agent.process(
        message="Genera un informe Word",
        account_email="usuario@example.com",
        conversation_id="conversacion_002"
    )

    assert result["file"] is not None


def test_document_agent_real_word_integration(
    isolated_database,
    tmp_path,
    monkeypatch
):
    from pathlib import Path
    from docx import Document

    # Preparar las tablas en SQLite temporal.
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

    # Simular la respuesta de la IA.
    monkeypatch.setattr(
        document_agent_module,
        "ask_llm",
        lambda *args, **kwargs: (
            "TITULO_DOCUMENTO: Informe profesional de prueba\n"
            "## Resumen ejecutivo\n"
            "Este es el primer parrafo y continua\n"
            "en una segunda linea del mismo parrafo.\n"
            "\n"
            "Este es un segundo parrafo independiente.\n"
            "## Conclusiones\n"
            "El documento conserva su estructura."
        )
    )

    agent = DocumentAgent()
    agent.output_dir = tmp_path

    result = agent.process(
        message="Genera un informe Word profesional",
        account_email="usuario@example.com",
        conversation_id="conversacion_integracion"
    )

    assert result["file"] is not None

    file_id = result["file"]["id"]

    # Recuperar la ruta registrada en SQLite temporal.
    with sqlite3.connect(isolated_database) as connection:
        row = connection.execute(
            """
            SELECT file_path, account_email, conversation_id
            FROM generated_files
            WHERE id = ?
            """,
            (file_id,)
        ).fetchone()

    assert row is not None
    assert row[1] == "usuario@example.com"
    assert row[2] == "conversacion_integracion"

    # Abrir el Word real generado.
    file_path = Path(row[0])

    assert file_path.is_file()
    assert file_path.suffix == ".docx"

    document = Document(file_path)

    paragraphs = [
        paragraph.text
        for paragraph in document.paragraphs
        if paragraph.text.strip()
    ]

    assert "Informe profesional de prueba" in paragraphs
    assert "Resumen ejecutivo" in paragraphs
    assert "Conclusiones" in paragraphs

    assert (
        "Este es el primer parrafo y continua "
        "en una segunda linea del mismo parrafo."
    ) in paragraphs

    assert "Este es un segundo parrafo independiente." in paragraphs

    assert not any(
        paragraph.strip() == "BRLOX AI"
        for paragraph in paragraphs
    )


def test_document_agent_generates_chart_from_valid_data(
    isolated_database,
    tmp_path,
    monkeypatch
):
    # Simular contenido con datos numericos explicitos.
    content = (
        "TITULO_DOCUMENTO: Informe de resultados\n"
        "## Resultados\n"
        "Los datos proporcionados son:\n"
        "| Categoria | Valor |\n"
        "|---|---|\n"
        "| A | 10 |\n"
        "| B | 20 |\n"
        "| C | 15 |\n"
        "\n"
        "## Conclusiones\n"
        "La categoria B presenta el valor mas alto."
    )

    monkeypatch.setattr(
        document_agent_module,
        "ask_llm",
        lambda *args, **kwargs: content
    )

    # Registrar si se solicita generar un grafico.
    generated_charts = []

    def fake_generate_chart(title, labels, values, output_dir):
        generated_charts.append({
            "title": title,
            "labels": labels,
            "values": values
        })

        image_path = tmp_path / "grafico.png"
        image_path.write_bytes(b"grafico_simulado")

        return str(image_path)

    monkeypatch.setattr(
        document_agent_module,
        "generate_chart",
        fake_generate_chart
    )

    # Comprobar que se solicita un grafico con datos validos.
    agent = DocumentAgent()
    agent.output_dir = tmp_path

    # Capturar la llamada al generador Word sin guardar en SQLite.
    def fake_generate_word(title, content, output_dir, images=None):
        assert title == "Informe de resultados"
        assert images is not None
        assert len(images) == 1

        file_path = tmp_path / "informe.docx"
        file_path.write_bytes(b"documento_simulado")

        return str(file_path)

    monkeypatch.setattr(
        document_agent_module,
        "generate_word",
        fake_generate_word
    )

    # Evitar el registro real durante esta prueba.
    monkeypatch.setattr(
        document_agent_module,
        "save_generated_file",
        lambda **kwargs: "archivo_prueba"
    )

    result = agent.process(
        message=(
            "Genera un informe con un grafico de barras "
            "utilizando los datos A=10, B=20 y C=15"
        ),
        account_email="usuario@example.com",
        conversation_id="prueba_graficos"
    )

    assert result["file"] is not None

    assert len(generated_charts) == 1
    assert generated_charts[0]["labels"] == ["A", "B", "C"]
    assert generated_charts[0]["values"] == [10, 20, 15]


def test_document_agent_creates_real_word_with_chart(
    tmp_path,
    monkeypatch
):
    from pathlib import Path
    from docx import Document

    # Simular unicamente la respuesta de la IA.
    content = (
        "TITULO_DOCUMENTO: Informe con grafico real\n"
        "## Resultados\n"
        "Comparacion de categorias.\n"
        "| Categoria | Valor |\n"
        "|---|---|\n"
        "| A | 10 |\n"
        "| B | 20 |\n"
        "| C | 15 |\n"
        "\n"
        "## Conclusiones\n"
        "La categoria B presenta el valor mas alto."
    )

    monkeypatch.setattr(
        document_agent_module,
        "ask_llm",
        lambda *args, **kwargs: content
    )

    # Evitar el registro en la base de datos.
    monkeypatch.setattr(
        document_agent_module,
        "save_generated_file",
        lambda **kwargs: "archivo_prueba"
    )

    agent = DocumentAgent()
    agent.output_dir = tmp_path

    result = agent.process(
        message=(
            "Genera un informe con un grafico de barras "
            "utilizando A=10, B=20 y C=15"
        ),
        account_email="usuario@example.com",
        conversation_id="integracion_grafico_real"
    )

    assert result["file"] is not None

    # Localizar el DOCX generado realmente.
    word_files = list(Path(tmp_path).glob("*.docx"))

    assert len(word_files) == 1

    document = Document(word_files[0])

    # El Word debe contener un grafico real.
    assert len(document.inline_shapes) == 1

    # Conservar la tabla original.
    assert len(document.tables) == 1

    # Conservar los apartados.
    paragraphs = [
        paragraph.text
        for paragraph in document.paragraphs
    ]

    assert "Resultados" in paragraphs
    assert "Conclusiones" in paragraphs

    # Comprobar que el grafico aparece despues de la tabla.
    from docx.oxml.ns import qn

    body_elements = list(document.element.body)

    table_positions = [
        index
        for index, element in enumerate(body_elements)
        if element.tag == qn("w:tbl")
    ]

    image_positions = [
        index
        for index, element in enumerate(body_elements)
        if element.tag == qn("w:p")
        and element.xpath(".//w:drawing")
    ]

    conclusion_positions = [
        index
        for index, element in enumerate(body_elements)
        if element.tag == qn("w:p")
        and "Conclusiones" in "".join(element.itertext())
    ]

    assert len(table_positions) == 1
    assert len(image_positions) == 1
    assert len(conclusion_positions) == 1

    assert (
        table_positions[0]
        < image_positions[0]
        < conclusion_positions[0]
    )


def test_document_agent_places_chart_after_correct_table(
    tmp_path,
    monkeypatch
):
    from pathlib import Path
    from docx import Document
    from docx.oxml.ns import qn

    content = (
        "TITULO_DOCUMENTO: Informe con varias tablas\n"
        "## Inventario\n"
        "| Producto | Codigo |\n"
        "|---|---|\n"
        "| Teclado | 1001 |\n"
        "| Raton | 1002 |\n"
        "\n"
        "## Resultados\n"
        "| Categoria | Valor |\n"
        "|---|---|\n"
        "| A | 10 |\n"
        "| B | 20 |\n"
        "| C | 15 |\n"
        "\n"
        "## Conclusiones\n"
        "La categoria B tiene el valor mas alto."
    )

    monkeypatch.setattr(
        document_agent_module,
        "ask_llm",
        lambda *args, **kwargs: content
    )

    monkeypatch.setattr(
        document_agent_module,
        "save_generated_file",
        lambda **kwargs: "archivo_prueba"
    )

    agent = DocumentAgent()
    agent.output_dir = tmp_path

    result = agent.process(
        message="Genera un informe con grafico de barras",
        account_email="usuario@example.com",
        conversation_id="prueba_varias_tablas"
    )

    assert result["file"] is not None

    word_files = list(Path(tmp_path).glob("*.docx"))
    assert len(word_files) == 1

    document = Document(word_files[0])

    assert len(document.tables) == 2
    assert len(document.inline_shapes) == 1

    body_elements = list(document.element.body)

    table_positions = [
        index
        for index, element in enumerate(body_elements)
        if element.tag == qn("w:tbl")
    ]

    image_positions = [
        index
        for index, element in enumerate(body_elements)
        if element.tag == qn("w:p")
        and element.xpath(".//w:drawing")
    ]

    assert len(table_positions) == 2
    assert len(image_positions) == 1

    assert (
        table_positions[0]
        < table_positions[1]
        < image_positions[0]
    )


def test_document_agent_does_not_generate_unrequested_chart(
    tmp_path,
    monkeypatch
):
    from pathlib import Path
    from docx import Document

    content = (
        "TITULO_DOCUMENTO: Informe sin graficos\n"
        "## Resultados\n"
        "| Categoria | Valor |\n"
        "|---|---|\n"
        "| A | 10 |\n"
        "| B | 20 |\n"
        "| C | 15 |\n"
        "\n"
        "## Conclusiones\n"
        "La categoria B tiene el valor mas alto."
    )

    monkeypatch.setattr(
        document_agent_module,
        "ask_llm",
        lambda *args, **kwargs: content
    )

    # Si se intenta generar un grafico, la prueba debe fallar.
    def forbidden_generate_chart(*args, **kwargs):
        raise AssertionError("No debe generarse un grafico")

    monkeypatch.setattr(
        document_agent_module,
        "generate_chart",
        forbidden_generate_chart
    )

    # Evitar registrar archivos en la base de datos.
    monkeypatch.setattr(
        document_agent_module,
        "save_generated_file",
        lambda **kwargs: "archivo_prueba"
    )

    agent = DocumentAgent()
    agent.output_dir = tmp_path

    result = agent.process(
        message="Genera un informe Word con esta tabla de resultados",
        account_email="usuario@example.com",
        conversation_id="sin_grafico"
    )

    assert result["file"] is not None

    word_files = list(Path(tmp_path).glob("*.docx"))
    assert len(word_files) == 1

    document = Document(word_files[0])

    assert len(document.tables) == 1
    assert len(document.inline_shapes) == 0