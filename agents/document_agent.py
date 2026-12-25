from pathlib import Path

from tools.document_generator import (
    generate_word,
    generate_excel,
    generate_pdf,
    generate_chart,
    generate_csv,
    generate_json,
    generate_xml,
)

from memory.generated_file_store import save_generated_file
from memory.pending_document_store import (
    save_pending_document,
    get_pending_document,
    delete_pending_document,
)
from agents.llm_agent import ask_llm

def extract_chart_data_from_markdown(content: str):
    """
    Extrae categorias y valores numericos de una tabla Markdown.
    Devuelve None cuando no encuentra datos validos.
    """
    import math
    import re

    lines = content.splitlines()

    for index in range(len(lines) - 3):
        header = lines[index].strip()
        separator = lines[index + 1].strip()

        if not (
            header.startswith("|")
            and header.endswith("|")
            and separator.startswith("|")
            and separator.endswith("|")
        ):
            continue

        headers = [cell.strip() for cell in header.strip("|").split("|")]
        separators = [
            cell.strip()
            for cell in separator.strip("|").split("|")
        ]

        if len(headers) != 2 or len(separators) != 2:
            continue

        # Evitar representar identificadores como cantidades.
        identifier_headers = {
            "codigo", "código", "code",
            "identificador", "identifier", "identifiant",
            "id", "referencia", "référence", "reference",
            "numero de serie", "número de serie",
            "serial number", "numéro de série"
        }

        value_header = headers[1].strip().lower()

        if value_header in identifier_headers:
            continue

        if not all(
            re.fullmatch(r":?-{3,}:?", cell)
            for cell in separators
        ):
            continue

        labels = []
        values = []

        for line in lines[index + 2:]:
            text = line.strip()

            if not (text.startswith("|") and text.endswith("|")):
                break

            cells = [cell.strip() for cell in text.strip("|").split("|")]

            if len(cells) != 2:
                break

            label, raw_value = cells

            if not label or not raw_value:
                break

            try:
                value = float(raw_value)
            except ValueError:
                break

            if not math.isfinite(value):
                break

            labels.append(label)
            values.append(value)

        if len(labels) >= 2 and len(set(labels)) == len(labels):
            return labels, values, index


    return None

class DocumentAgent:
    """
    Agente encargado de generar documentos para BRLOX AI.
    """

    def __init__(self):
        self.output_dir = Path("data/generated_files")

    def process(
        self,
        message: str,
        account_email: str,
        conversation_id: str = "",
        session_key: str = ""
    ) -> dict:
        """
        Procesa una solicitud de generación de documentos.
        """
        if not message or not message.strip():
            return {
                "assistant": "Debes indicar qué documento deseas generar.",
                "file": None
            }

        if not account_email or not account_email.strip():
            return {
                "assistant": "Es necesario iniciar sesión para generar documentos.",
                "file": None
            }

        title = "Documento"
        # Recuperar una solicitud documental pendiente de esta conversación.
        pending_document = None

        if session_key and conversation_id:
            pending_document = get_pending_document(
                session_key,
                account_email,
                conversation_id,
            )

        if pending_document is not None:
            original_message = pending_document["original_message"]

            message = (
                f"{original_message}\n\n"
                f"Aclaración del usuario:\n{message.strip()}"
            )
        # Detectar solicitudes Word sin un tema especificado.
        normalized_message = " ".join(message.lower().strip().split())

        generic_word_requests = {
            "créame un documento word",
            "creame un documento word",
            "crea un documento word",
            "genera un documento word",
            "hazme un documento word",
            "genera un word",
            "crea un word",
            "create a word document",
            "generate a word document",
            "crée un document word",
            "cree un document word",
            "génère un document word",
            "genere un document word",
        }

        if (
            session_key
            and conversation_id
            and normalized_message in generic_word_requests
        ):
            save_pending_document(
                session_key,
                account_email,
                conversation_id,
                message.strip(),
            )

            return {
                "assistant": "¿Sobre qué tema quieres que prepare el documento?",
                "file": None,
            }

        prompt = f"""
Redacta el contenido de un documento Word profesional.

Solicitud del usuario:
{message.strip()}

Instrucciones:
- Escribe en el mismo idioma que utiliza el usuario.
- Desarrolla el tema solicitado con información útil y ejemplos cuando corresponda.
- Desarrolla cada apartado con profundidad proporcional a su importancia, aportando explicaciones concretas, contexto y ejemplos relevantes.
- Evita repetir ideas, frases o párrafos para aumentar artificialmente la extensión del documento.
- Cuando el contenido requiera referencias, incluye fuentes identificables y pertinentes; no inventes autores, publicaciones, enlaces ni citas.
- Prioriza la precisión y la utilidad del contenido frente a la longitud; no añadas apartados ni información de relleno.
- Respeta la estructura, extensión y apartados solicitados por el usuario.
- Si el usuario no especifica una estructura, organiza el contenido de forma profesional.
- En informes profesionales, tecnicos o ejecutivos, incluye un apartado ## Resumen ejecutivo cuando ayude a comprender rapidamente el objetivo, los hallazgos y las conclusiones principales.
- Adapta la extension del resumen a la complejidad del documento; evita resúmenes innecesariamente largos.
- El resumen debe sintetizar informacion desarrollada en el documento, sin inventar datos, resultados ni conclusiones.
- Si el usuario ya proporciona un resumen ejecutivo, conservalo y mejoralo solo cuando sea necesario, sin duplicarlo.
- No añadas un resumen ejecutivo cuando el tipo de documento no lo requiera o el usuario solicite expresamente omitirlo.
- Utiliza ## seguido de un espacio para identificar cada apartado principal.
- Utiliza ### seguido de un espacio para identificar los subapartados.
- Utiliza listas Markdown con guion (- Elemento) para enumeraciones sin orden obligatorio.
- Utiliza listas Markdown numeradas (1. Elemento, 2. Elemento) para procedimientos y secuencias ordenadas.
- Escribe siempre los titulos y subapartados con ## o ###, aunque formen parte de una estructura numerada.
- No utilices numeracion manual al inicio de los titulos; reserva ese formato para los elementos de listas numeradas.
- Escribe los párrafos normales sin símbolos Markdown.
- Antes del contenido, escribe una línea con el formato TITULO_DOCUMENTO: seguida de un título breve, profesional y adecuado al tema solicitado.
- Escribe el título en el idioma solicitado por el usuario.
- La portada del documento se genera automáticamente y no debes redactarla dentro del contenido.
- No incluyas apartados titulados "Portada" ni "Cubierta", salvo que el usuario solicite expresamente contenido sobre esos conceptos.
- Después del título, comienza directamente con el primer apartado real del documento.
- No repitas el título principal dentro del contenido.
- No copies literalmente la solicitud.
- No incluyas instrucciones internas ni explicaciones sobre el proceso.
- No incluyas BRLOX AI como marca, empresa, autor, firma o entidad responsable del documento, salvo que el usuario lo solicite expresamente o sea parte del tema solicitado.
- Si el usuario especifica una empresa, organización o autor, respeta esa información sin sustituirla por BRLOX AI.
- No añadas logotipos, firmas ni referencias comerciales que el usuario no haya solicitado.
- Devuelve únicamente el contenido del documento.
"""

        content = ask_llm(
            prompt,
            tone="profesional",
            document_mode=True
        )

        if (
            not isinstance(content, str)
            or not content.strip()
            or "BRLOX AI no puede procesar tu consulta" in content
        ):
            return {
                "assistant": (
                    "No he podido generar el documento porque "
                    "el servicio de IA no está disponible. "
                    "Inténtalo de nuevo más tarde."
                ),
                "file": None
            }

        # Extraer el título dinámico sin eliminar apartados.
        content = content.strip()
        lines = content.splitlines()

        if lines:
            first_line = lines[0].strip()

            if first_line.startswith("TITULO_DOCUMENTO:"):
                candidate_title = first_line.split(":", 1)[1].strip()

                if 5 <= len(candidate_title) <= 120:
                    title = candidate_title
                    content = "\n".join(lines[1:]).strip()
        # Generar un grafico cuando el usuario lo solicite
        # y existan datos numericos validos.
        images = None

        chart_requested = any(
            term in message.lower()
            for term in (
                "grafico", "gráfico",
                "chart", "graph",
                "graphique", "diagramme"
            )
        )

        if chart_requested:
            chart_data = extract_chart_data_from_markdown(content)

            if chart_data is not None:
                labels, values, table_start_index = chart_data

                chart_path = generate_chart(
                    "Comparacion de resultados",
                    labels,
                    values,
                    str(self.output_dir)
                )

                image_id = "grafico_resultados"

                images = {
                    image_id: chart_path
                }

                # Insertar el grafico despues de la tabla seleccionada.
                content_lines = content.splitlines()
                insert_at = table_start_index + 2

                while (
                    insert_at < len(content_lines)
                    and content_lines[insert_at].strip().startswith("|")
                    and content_lines[insert_at].strip().endswith("|")
                ):
                    insert_at += 1

                content_lines.insert(
                    insert_at,
                    f"[IMAGEN: {image_id}]"
                )

                content = "\n".join(content_lines)
        if images:
            file_path = generate_word(
                title,
                content,
                str(self.output_dir),
                images=images
            )
        else:
            file_path = generate_word(
                title,
                content,
                str(self.output_dir)
            )

        # Registrar el documento generado.
        file_id = save_generated_file(
            account_email=account_email,
            file_name="documento_brlox.docx",
            file_path=str(Path(file_path).resolve()),
            file_type="docx",
            conversation_id=conversation_id
        )

        # Eliminar la solicitud pendiente solo tras registrar el documento.
        if pending_document is not None:
            delete_pending_document(
                session_key,
                account_email,
                conversation_id,
            )

        return {
            "assistant": "He generado tu documento Word.",
            "file": {
                "id": file_id,
                "name": "documento_brlox.docx",
                "type": "docx",
                "download_url": f"/files/download/{file_id}"
            }
        }