from pathlib import Path

from docx import Document

from tools.document_generator import generate_word


def test_generate_word_creates_valid_docx(tmp_path):

    title = "Informe profesional de prueba"

    content = (
        "## Resumen ejecutivo\n"
        "Este documento verifica la generacion Word.\n"
        "### Objetivos\n"
        "Comprobar titulos, apartados y contenido.\n"
        "## Conclusiones\n"
        "La estructura debe conservarse."
    )

    # Generar un documento Word real en un directorio temporal.
    file_path = generate_word(
        title,
        content,
        str(tmp_path)
    )

    # Comprobar que el archivo existe.
    generated_file = Path(file_path)

    assert generated_file.is_file()
    assert generated_file.suffix == ".docx"

    # Abrir el documento con python-docx.
    document = Document(file_path)

    paragraphs = [
        paragraph.text
        for paragraph in document.paragraphs
        if paragraph.text.strip()
    ]

    assert title in paragraphs
    assert "Resumen ejecutivo" in paragraphs
    assert "Objetivos" in paragraphs
    assert "Conclusiones" in paragraphs

    assert (
        "Este documento verifica la generacion Word."
        in paragraphs
    )

    # Comprobar los niveles de encabezado.
    headings = {
        paragraph.text: paragraph.style.name
        for paragraph in document.paragraphs
        if paragraph.text.strip()
    }

    assert headings[title] == "Heading 1"
    assert headings["Resumen ejecutivo"] == "Heading 2"
    assert headings["Objetivos"] == "Heading 3"
    assert headings["Conclusiones"] == "Heading 2"


    # Comprobar la portada sin marca obligatoria.
    assert document.paragraphs[0].text == title

    # La plataforma no debe aparecer como marca independiente.
    assert not any(
        paragraph.text.strip() == "BRLOX AI"
        for paragraph in document.paragraphs
    )

    # El titulo debe conservarse tambien en el cuerpo.
    assert sum(
        paragraph.text == title
        for paragraph in document.paragraphs
    ) == 2

    # Comprobar que existe un salto de pagina.
    page_breaks = document.element.body.xpath(
        './/w:br[@w:type="page"]'
    )

    assert len(page_breaks) >= 1


def test_generate_word_preserves_paragraph_structure(tmp_path):
    title = "Prueba de estructura de parrafos"

    content = (
        "## Introduccion\n"
        "Este es el primer parrafo y continua\n"
        "en una segunda linea del mismo parrafo.\n"
        "\n"
        "Este es un segundo parrafo independiente.\n"
        "\n"
        "## Conclusiones\n"
        "El documento debe conservar su estructura."
    )

    file_path = generate_word(
        title,
        content,
        str(tmp_path)
    )

    document = Document(file_path)

    paragraphs = [
        paragraph.text
        for paragraph in document.paragraphs
        if paragraph.text.strip()
    ]

    # Las dos lineas deben formar un unico parrafo.
    assert (
        "Este es el primer parrafo y continua "
        "en una segunda linea del mismo parrafo."
    ) in paragraphs

    # El segundo parrafo debe mantenerse independiente.
    assert "Este es un segundo parrafo independiente." in paragraphs

    # Los apartados deben conservarse.
    assert "Introduccion" in paragraphs
    assert "Conclusiones" in paragraphs
