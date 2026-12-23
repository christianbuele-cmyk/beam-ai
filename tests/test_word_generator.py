from pathlib import Path

from docx import Document
from docx.oxml.ns import qn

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

    assert paragraphs.count(title) == 1
    assert headings[title] == "Normal"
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

    # El titulo debe aparecer una sola vez, en la portada.
    assert sum(
        paragraph.text == title
        for paragraph in document.paragraphs
    ) == 1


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


def test_generate_word_converts_markdown_tables(tmp_path):
    title = "Prueba de tablas Word"

    content = (
        "## Tipos de codigos\n"
        "\n"
        "| Codigo | Aplicacion |\n"
        "|---|---|\n"
        "| EAN-13 | Comercio |\n"
        "| Code 128 | Logistica |\n"
        "\n"
        "La tabla debe aparecer antes de este parrafo."
    )

    file_path = generate_word(
        title,
        content,
        str(tmp_path)
    )

    document = Document(file_path)

    # Debe existir una tabla real de Word.
    assert len(document.tables) == 1

    table = document.tables[0]

    # Comprobar dimensiones.
    assert len(table.rows) == 3
    assert len(table.columns) == 2

    # Comprobar encabezados.
    assert table.cell(0, 0).text == "Codigo"
    assert table.cell(0, 1).text == "Aplicacion"

    # Comprobar contenido.
    assert table.cell(1, 0).text == "EAN-13"
    assert table.cell(1, 1).text == "Comercio"
    assert table.cell(2, 0).text == "Code 128"
    assert table.cell(2, 1).text == "Logistica"
    # Comprobar el formato profesional de los encabezados.
    for cell in table.rows[0].cells:

        # Verificar el fondo azul claro.
        shading = cell._tc.tcPr.find(qn("w:shd"))

        assert shading is not None
        assert shading.get(qn("w:fill")) == "DCEAF7"

        # Verificar negrita y color azul oscuro.
        for paragraph in cell.paragraphs:
            for run in paragraph.runs:
                assert run.bold is True
                assert str(run.font.color.rgb) == "233755"

    # El contenido posterior debe conservarse.
    assert any(
        paragraph.text == "La tabla debe aparecer antes de este parrafo."
        for paragraph in document.paragraphs
    )


def test_generate_word_table_at_end(tmp_path):
    title = "Tabla al final"

    content = (
        "## Inventario\n"
        "\n"
        "| Producto | Cantidad |\n"
        "|---|---|\n"
        "| Teclado | 10 |\n"
        "| Raton | 5 |"
    )

    file_path = generate_word(
        title,
        content,
        str(tmp_path)
    )

    document = Document(file_path)

    assert len(document.tables) == 1

    table = document.tables[0]

    assert len(table.rows) == 3
    assert len(table.columns) == 2

    assert table.cell(0, 0).text == "Producto"
    assert table.cell(0, 1).text == "Cantidad"

    assert table.cell(1, 0).text == "Teclado"
    assert table.cell(1, 1).text == "10"

    assert table.cell(2, 0).text == "Raton"
    assert table.cell(2, 1).text == "5"


def test_generate_word_multiple_tables(tmp_path):
    title = "Documento con varias tablas"

    content = (
        "## Primera tabla\n"
        "\n"
        "| Producto | Cantidad |\n"
        "|---|---|\n"
        "| Teclado | 10 |\n"
        "\n"
        "Texto entre ambas tablas.\n"
        "\n"
        "## Segunda tabla\n"
        "\n"
        "| Codigo | Estado | Responsable |\n"
        "|---|---|---|\n"
        "| A001 | Activo | Equipo A |\n"
        "| A002 | Pendiente | Equipo B |"
    )

    file_path = generate_word(
        title,
        content,
        str(tmp_path)
    )

    document = Document(file_path)

    assert len(document.tables) == 2

    first_table = document.tables[0]
    second_table = document.tables[1]

    # Primera tabla: dos columnas.
    assert len(first_table.columns) == 2
    assert len(first_table.rows) == 2
    assert first_table.cell(1, 0).text == "Teclado"

    # Segunda tabla: tres columnas.
    assert len(second_table.columns) == 3
    assert len(second_table.rows) == 3
    assert second_table.cell(2, 0).text == "A002"
    assert second_table.cell(2, 2).text == "Equipo B"

    # Conservar el texto entre tablas.
    assert any(
        paragraph.text == "Texto entre ambas tablas."
        for paragraph in document.paragraphs
    )


def test_generate_word_ignores_invalid_markdown_table(tmp_path):
    title = "Documento sin tablas validas"

    content = (
        "## Observaciones\n"
        "\n"
        "| Este texto parece una tabla |\n"
        "\n"
        "Pero no contiene encabezados ni separadores validos."
    )

    file_path = generate_word(
        title,
        content,
        str(tmp_path)
    )

    document = Document(file_path)

    # No debe generarse ninguna tabla.
    assert len(document.tables) == 0

    # El texto original debe conservarse.
    paragraphs = [
        paragraph.text
        for paragraph in document.paragraphs
    ]

    assert "| Este texto parece una tabla |" in paragraphs

    assert (
        "Pero no contiene encabezados ni separadores validos."
        in paragraphs
    )


def test_generate_word_preserves_malformed_table_rows(tmp_path):
    title = "Tabla con columnas incorrectas"

    content = (
        "## Inventario\n"
        "\n"
        "| Producto | Cantidad |\n"
        "|---|---|\n"
        "| Teclado | 10 | Extra |\n"
        "| Raton |\n"
        "\n"
        "Fin del inventario."
    )

    file_path = generate_word(
        title,
        content,
        str(tmp_path)
    )

    document = Document(file_path)

    # Una tabla con filas inconsistentes no debe
    # convertirse perdiendo informacion.
    assert len(document.tables) == 0

    paragraphs = [
        paragraph.text
        for paragraph in document.paragraphs
    ]

    # Conservar todas las filas originales.
    assert "| Producto | Cantidad |" in paragraphs
    assert "|---|---|" in paragraphs
    assert "| Teclado | 10 | Extra |" in paragraphs
    assert "| Raton |" in paragraphs

    # Conservar tambien el contenido posterior.
    assert "Fin del inventario." in paragraphs


def test_generate_word_table_rows_do_not_split(tmp_path):
    title = "Tabla sin division de filas"

    content = (
        "## Inventario\n"
        "\n"
        "| Producto | Cantidad |\n"
        "|---|---|\n"
        "| Teclado | 10 |\n"
        "| Raton | 5 |"
    )

    file_path = generate_word(
        title,
        content,
        str(tmp_path)
    )

    document = Document(file_path)

    assert len(document.tables) == 1

    table = document.tables[0]

    # Todas las filas deben tener w:cantSplit.
    for row in table.rows:
        row_properties = row._tr.get_or_add_trPr()

        cant_split = row_properties.find(qn("w:cantSplit"))

        assert cant_split is not None

def test_generate_word_long_table_rows_can_split(tmp_path):
    title = "Tabla con fila extensa"

    long_text = (
        "Descripcion tecnica extensa que debe poder "
        "dividirse entre paginas sin ocultar contenido. "
    ) * 30

    content = (
        "## Inventario\n"
        "\n"
        "| Producto | Descripcion |\n"
        "|---|---|\n"
        f"| Servidor | {long_text} |"
    )

    file_path = generate_word(
        title,
        content,
        str(tmp_path)
    )

    document = Document(file_path)

    assert len(document.tables) == 1

    table = document.tables[0]

    assert len(table.rows) == 2
    assert table.cell(1, 1).text == long_text.strip()

    # La cabecera debe permanecer protegida.
    header_properties = table.rows[0]._tr.get_or_add_trPr()

    assert header_properties.find(qn("w:cantSplit")) is not None

    # La fila extensa debe poder dividirse entre paginas.
    data_properties = table.rows[1]._tr.get_or_add_trPr()

    assert data_properties.find(qn("w:cantSplit")) is None

def test_generate_word_table_header_repeats(tmp_path):
    title = "Tabla con cabecera repetible"

    content = (
        "## Inventario\n"
        "\n"
        "| Producto | Cantidad |\n"
        "|---|---|\n"
        "| Teclado | 10 |\n"
        "| Raton | 5 |"
    )

    file_path = generate_word(
        title,
        content,
        str(tmp_path)
    )

    document = Document(file_path)

    assert len(document.tables) == 1

    table = document.tables[0]

    # La primera fila debe ser una cabecera repetible.
    header_properties = table.rows[0]._tr.get_or_add_trPr()

    tbl_header = header_properties.find(qn("w:tblHeader"))

    assert tbl_header is not None

    # Las filas de datos no deben ser cabeceras repetibles.
    for row in table.rows[1:]:
        row_properties = row._tr.get_or_add_trPr()

        assert row_properties.find(qn("w:tblHeader")) is None


def test_generate_word_table_uses_available_width(tmp_path):
    title = "Tabla ajustada a los margenes"

    content = (
        "## Inventario\n"
        "\n"
        "| Producto | Cantidad |\n"
        "|---|---|\n"
        "| Teclado | 10 |\n"
        "| Raton | 5 |"
    )

    file_path = generate_word(
        title,
        content,
        str(tmp_path)
    )

    document = Document(file_path)

    assert len(document.tables) == 1

    table = document.tables[0]
    section = document.sections[0]

    # Calcular el ancho disponible entre margenes.
    available_width = (
        section.page_width
        - section.left_margin
        - section.right_margin
    )

    # La tabla debe utilizar el ancho disponible.
    total_column_width = sum(
        column.width
        for column in table.columns
    )

    assert abs(total_column_width - available_width) <= 12700

def test_generate_word_has_professional_footer(tmp_path):
    title = "Informe profesional"

    content = (
        "## Resumen ejecutivo\n"
        "Contenido de prueba.\n"
        "## Conclusiones\n"
        "Resultado final."
    )

    file_path = generate_word(
        title,
        content,
        str(tmp_path)
    )

    document = Document(file_path)
    section = document.sections[0]

    # La portada debe tener encabezado y pie diferenciados.
    assert section.different_first_page_header_footer is True

    # El pie debe incluir el titulo del documento.
    footer_text = " ".join(
        paragraph.text
        for paragraph in section.footer.paragraphs
    )

    assert title in footer_text

    # La numeracion debe utilizar el campo PAGE de Word.
    footer_xml = section.footer._element.xml

    assert "PAGE" in footer_xml

    # La portada no debe mostrar el mismo pie.
    first_footer_text = " ".join(
        paragraph.text
        for paragraph in section.first_page_footer.paragraphs
    )

    assert title not in first_footer_text


def test_generate_word_converts_markdown_lists(tmp_path):
    title = "Documento con listas"

    content = (
        "## Recomendaciones\n"
        "\n"
        "- Revisar el inventario\n"
        "- Validar los codigos\n"
        "\n"
        "## Procedimiento\n"
        "\n"
        "1. Preparar el equipo\n"
        "2. Ejecutar la comprobacion\n"
        "3. Registrar los resultados"
    )

    file_path = generate_word(
        title,
        content,
        str(tmp_path)
    )

    document = Document(file_path)

    bullet_items = [
        paragraph.text
        for paragraph in document.paragraphs
        if paragraph.style.name == "List Bullet"
    ]

    numbered_items = [
        paragraph.text
        for paragraph in document.paragraphs
        if paragraph.style.name == "List Number"
    ]

    assert bullet_items == [
        "Revisar el inventario",
        "Validar los codigos"
    ]

    assert numbered_items == [
        "Preparar el equipo",
        "Ejecutar la comprobacion",
        "Registrar los resultados"
    ]


def test_generate_word_inserts_image_at_placeholder(tmp_path):
    from tools.document_generator import generate_chart

    # Crear un grafico de prueba con datos sinteticos.
    image_path = generate_chart(
        "Grafico de prueba",
        ["A", "B", "C"],
        [10, 20, 15],
        str(tmp_path)
    )

    title = "Informe con grafico"

    content = (
        "## Resultados\n"
        "El siguiente grafico muestra los datos.\n"
        "\n"
        "[IMAGEN: grafico_resultados]\n"
        "\n"
        "## Conclusiones\n"
        "El grafico se ha incorporado correctamente."
    )

    file_path = generate_word(
        title,
        content,
        str(tmp_path),
        images={
            "grafico_resultados": image_path
        }
    )

    document = Document(file_path)

    # Debe existir una imagen real en el documento.
    assert len(document.inline_shapes) == 1

    # La imagen no debe superar el ancho disponible.
    section = document.sections[0]

    available_width = (
        section.page_width
        - section.left_margin
        - section.right_margin
    )

    assert document.inline_shapes[0].width <= available_width

    # El marcador no debe aparecer como texto.
    paragraphs = [
        paragraph.text
        for paragraph in document.paragraphs
    ]

    assert "[IMAGEN: grafico_resultados]" not in paragraphs
