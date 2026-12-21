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
from agents.llm_agent import ask_llm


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
        conversation_id: str = ""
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
- Después del título, comienza el contenido con los apartados correspondientes.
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
        file_path = generate_word(
            title,
            content,
            str(self.output_dir)
        )

        file_id = save_generated_file(
            account_email=account_email,
            file_name="documento_brlox.docx",
            file_path=str(Path(file_path).resolve()),
            file_type="docx",
            conversation_id=conversation_id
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