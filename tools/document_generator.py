import csv
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from uuid import uuid4

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from openpyxl import Workbook
from reportlab.pdfgen import canvas

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt


def generate_word(
    title: str,
    content: str,
    output_dir: str,
    images: dict | None = None
) -> str:
    """
    Genera un documento Word y devuelve su ruta.
    """
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    file_name = f"{uuid4().hex}.docx"
    file_path = output_path / file_name

    document = Document()

    # Configurar una portada sin encabezado ni pie.
    section = document.sections[0]
    section.different_first_page_header_footer = True

    from docx.shared import Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH

    # Pie profesional para las paginas interiores.
    footer = section.footer
    footer_paragraph = footer.paragraphs[0]

    footer_paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT

    # Titulo del documento.
    footer_run = footer_paragraph.add_run(f"{title}  |  ")
    footer_run.font.name = "Aptos"
    footer_run.font.size = Pt(9)
    footer_run.font.color.rgb = RGBColor(100, 110, 125)

    # Campo automatico de numero de pagina.
    page_field = OxmlElement("w:fldSimple")
    page_field.set(qn("w:instr"), "PAGE")

    footer_paragraph._p.append(page_field)

    # Estilo del título principal
    title_style = document.styles["Heading 1"]
    title_style.font.name = "Aptos Display"
    title_style.font.size = Pt(20)
    title_style.font.bold = True
    title_style.font.color.rgb = RGBColor(47, 111, 196)

    # Estilo de los apartados principales
    heading_style = document.styles["Heading 2"]
    heading_style.font.name = "Aptos Display"
    heading_style.font.size = Pt(14)
    heading_style.font.bold = True
    heading_style.font.color.rgb = RGBColor(47, 111, 196)
    heading_style.paragraph_format.space_before = Pt(14)
    heading_style.paragraph_format.space_after = Pt(6)
    heading_style.paragraph_format.keep_with_next = True
    # Estilo del texto normal
    normal_style = document.styles["Normal"]
    normal_style.font.name = "Aptos"
    normal_style.font.size = Pt(11)
    normal_style.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    normal_style.paragraph_format.space_after = Pt(8)
    normal_style.paragraph_format.line_spacing = 1.15
    normal_style.paragraph_format.widow_control = True

    cover_title = document.add_paragraph()
    cover_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cover_title.paragraph_format.space_before = Pt(180)

    title_run = cover_title.add_run(title)
    title_run.font.name = "Aptos Display"
    title_run.font.size = Pt(28)
    title_run.font.bold = True
    title_run.font.color.rgb = RGBColor(35, 55, 85)

    # Separador profesional mediante borde real de Word.
    cover_separator = document.add_paragraph()
    cover_separator.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cover_separator.paragraph_format.space_before = Pt(18)

    paragraph_properties = cover_separator._p.get_or_add_pPr()
    borders = OxmlElement("w:pBdr")

    bottom_border = OxmlElement("w:bottom")
    bottom_border.set(qn("w:val"), "single")
    bottom_border.set(qn("w:sz"), "8")
    bottom_border.set(qn("w:color"), "2F6FC4")
    bottom_border.set(qn("w:space"), "4")

    borders.append(bottom_border)
    paragraph_properties.append(borders)


    document.add_page_break()

    # El titulo principal ya aparece en la portada.
    # Evitar repetirlo al comenzar el contenido.

    # Conservar la estructura de parrafos y apartados.
    lines = content.splitlines()
    paragraph_lines = []

    table_lines = []

    def parse_table_row(line):
        """
        Convierte una fila Markdown en una lista de celdas.
        """
        text = line.strip()

        if not text.startswith("|") or not text.endswith("|"):
            return None

        return [
            cell.strip()
            for cell in text.strip("|").split("|")
        ]

    def is_table_separator(line):
        """
        Detecta la fila separadora de una tabla Markdown.
        """
        cells = parse_table_row(line)

        if not cells:
            return False

        return all(
            re.fullmatch(r":?-{3,}:?", cell) is not None
            for cell in cells
        )

    def flush_table():
        """
        Convierte las filas Markdown acumuladas
        en una tabla real de Microsoft Word.
        """
        if not table_lines:
            return

        original_lines = table_lines.copy()

        rows = [
            parse_table_row(line)
            for line in table_lines
        ]

        table_lines.clear()

        # Comprobar que existe una estructura de tabla valida.
        valid_table = (
            len(rows) >= 2
            and rows[0] is not None
            and rows[1] is not None
            and len(rows[0]) > 0
            and len(rows[0]) == len(rows[1])
            and all(
                row is not None and len(row) == len(rows[0])
                for row in rows[2:]
            )
            and is_table_separator(original_lines[1])
        )

        if not valid_table:
            for original_line in original_lines:
                document.add_paragraph(original_line)
            return

        headers = rows[0]
        data_rows = rows[2:]

        table = document.add_table(
            rows=1,
            cols=len(headers)
        )

        table.style = "Table Grid"
        # Evitar que las filas se dividan entre paginas.
        for row in table.rows:
            row_properties = row._tr.get_or_add_trPr()

            cant_split = OxmlElement("w:cantSplit")
            row_properties.append(cant_split)

        # Repetir los encabezados cuando la tabla ocupe varias paginas.
        header_row = table.rows[0]
        header_properties = header_row._tr.get_or_add_trPr()

        repeat_header = OxmlElement("w:tblHeader")
        repeat_header.set(qn("w:val"), "true")
        header_properties.append(repeat_header)

        # Encabezados con formato profesional.
        for index, header in enumerate(headers):
            cell = table.cell(0, index)
            cell.text = header

            # Fondo azul claro.
            cell_properties = cell._tc.get_or_add_tcPr()

            shading = OxmlElement("w:shd")
            shading.set(qn("w:fill"), "DCEAF7")
            cell_properties.append(shading)

            # Texto alineado a la izquierda, en negrita y azul oscuro.
            for paragraph in cell.paragraphs:
                paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT

                for run in paragraph.runs:
                    run.bold = True
                    run.font.color.rgb = RGBColor(35, 55, 85)


        # Filas de datos.
        for row in data_rows:
            table_row = table.add_row()
            cells = table_row.cells

            # Proteger filas cortas y permitir dividir las extensas.
            row_text_length = max(
                (len(str(value)) for value in row),
                default=0
            )

            if row_text_length <= 500:
                row_properties = table_row._tr.get_or_add_trPr()

                cant_split = OxmlElement("w:cantSplit")
                row_properties.append(cant_split)

            for index, value in enumerate(row[:len(headers)]):
                cells[index].text = value

                for paragraph in cells[index].paragraphs:
                    paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT

    section_headings = {
        "introducción",
        "introduccion",
        "conclusión",
        "conclusion",
        "introduction",
        "introducción générale",
        "introduction générale",
    }

    def flush_paragraph():
        if paragraph_lines:
            document.add_paragraph(" ".join(paragraph_lines))
            paragraph_lines.clear()

    for line in lines:
        text = line.strip()

        # Acumular filas de tablas Markdown.
        if parse_table_row(text) is not None:
            flush_paragraph()
            table_lines.append(text)
            continue

        # Finalizar la tabla antes de procesar otro contenido.
        if table_lines:
            flush_table()

        # Una linea vacia separa parrafos.
        if not text:
            flush_paragraph()
            continue

        # Insertar imagenes en la posicion indicada.
        image_match = re.fullmatch(r"\[IMAGEN:\s*([^\]]+)\]", text)

        if image_match and images:
            image_id = image_match.group(1).strip()
            image_path = images.get(image_id)

            if image_path and Path(image_path).is_file():
                flush_paragraph()

                section = document.sections[0]
                available_width = (
                    section.page_width
                    - section.left_margin
                    - section.right_margin
                )

                document.add_picture(
                    str(image_path),
                    width=available_width
                )
                continue

        markdown_heading = re.match(r"^(#{1,3})\s+(.+)$", text)

        if markdown_heading:
            flush_paragraph()
            heading_text = markdown_heading.group(2).strip()
            heading_level = min(len(markdown_heading.group(1)), 3)
            document.add_heading(heading_text, level=heading_level)
            continue

        # Listas con viñetas Markdown.
        bullet_item = re.match(r"^[-*+]\s+(.+)$", text)

        if bullet_item:
            flush_paragraph()
            document.add_paragraph(
                bullet_item.group(1).strip(),
                style="List Bullet"
            )
            continue

        # Listas numeradas Markdown.
        numbered_item = re.match(r"^\d+[.)]\s+(.+)$", text)

        if numbered_item:
            flush_paragraph()
            document.add_paragraph(
                numbered_item.group(1).strip(),
                style="List Number"
            )
            continue
        if text.rstrip(":").lower() in section_headings:
            flush_paragraph()
            document.add_heading(text.rstrip(":"), level=2)
            continue

        # Las lineas consecutivas forman un mismo parrafo.
        paragraph_lines.append(text)

    # Guardar la ultima tabla pendiente.
    if table_lines:
        flush_table()

    # Guardar el ultimo parrafo pendiente.
    flush_paragraph()

    document.save(file_path)

    return str(file_path)


def generate_excel(
    title: str,
    headers: list,
    rows: list,
    output_dir: str
) -> str:
    """
    Genera un archivo Excel y devuelve su ruta.
    """
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    file_name = f"{uuid4().hex}.xlsx"
    file_path = output_path / file_name

    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = "Datos"

    worksheet.append([title])
    worksheet.append([])

    if headers:
        worksheet.append(headers)

    for row in rows:
        worksheet.append(row)

    workbook.save(file_path)

    return str(file_path)


def generate_pdf(title: str, content: str, output_dir: str) -> str:
    """
    Genera un documento PDF y devuelve su ruta.
    """
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    file_name = f"{uuid4().hex}.pdf"
    file_path = output_path / file_name

    pdf = canvas.Canvas(str(file_path))
    pdf.setTitle(title)

    page_width, page_height = pdf._pagesize
    margin = 50
    y_position = page_height - margin

    pdf.setFont("Helvetica-Bold", 16)
    pdf.drawString(margin, y_position, title[:80])

    y_position -= 40
    pdf.setFont("Helvetica", 11)

    for paragraph in content.split("\n"):
        if y_position < margin:
            pdf.showPage()
            pdf.setFont("Helvetica", 11)
            y_position = page_height - margin

        pdf.drawString(margin, y_position, paragraph[:100])
        y_position -= 18

    pdf.save()

    return str(file_path)


def generate_chart(
    title: str,
    labels: list,
    values: list,
    output_dir: str
) -> str:
    """
    Genera un gráfico de barras y devuelve su ruta.
    """
    if not labels or not values:
        raise ValueError("Los datos del gráfico no pueden estar vacíos.")

    if len(labels) != len(values):
        raise ValueError("Las etiquetas y los valores deben coincidir.")

    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    file_name = f"{uuid4().hex}.png"
    file_path = output_path / file_name

    fig, ax = plt.subplots(figsize=(8, 5))

    try:
        ax.bar(labels, values)
        ax.set_title(title)
        ax.set_ylabel("Valores")

        fig.tight_layout()
        fig.savefig(file_path, dpi=150)
    finally:
        plt.close(fig)

    return str(file_path)


def generate_csv(
    headers: list,
    rows: list,
    output_dir: str
) -> str:
    """
    Genera un archivo CSV y devuelve su ruta.
    """
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    file_name = f"{uuid4().hex}.csv"
    file_path = output_path / file_name

    with open(file_path, "w", newline="", encoding="utf-8-sig") as file:
        writer = csv.writer(file)

        if headers:
            writer.writerow(headers)

        writer.writerows(rows)

    return str(file_path)


def generate_json(
    data: dict | list,
    output_dir: str
) -> str:
    """
    Genera un archivo JSON y devuelve su ruta.
    """
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    file_name = f"{uuid4().hex}.json"
    file_path = output_path / file_name

    with open(file_path, "w", encoding="utf-8") as file:
        json.dump(
            data,
            file,
            ensure_ascii=False,
            indent=4
        )

    return str(file_path)


def generate_xml(
    data: dict,
    output_dir: str
) -> str:
    """
    Genera un archivo XML y devuelve su ruta.
    """
    if not isinstance(data, dict):
        raise ValueError("Los datos XML deben ser un diccionario.")

    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    file_name = f"{uuid4().hex}.xml"
    file_path = output_path / file_name

    root = ET.Element("documento")

    for key, value in data.items():
        item = ET.SubElement(root, "campo")
        item.set("nombre", str(key))
        item.text = str(value)

    tree = ET.ElementTree(root)

    ET.indent(tree, space="    ")

    tree.write(
        file_path,
        encoding="utf-8",
        xml_declaration=True
    )

    return str(file_path)
