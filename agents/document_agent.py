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


class DocumentAgent:
    """
    Agente encargado de generar documentos para BRLOX AI.
    """

    def __init__(self):
        self.output_dir = Path("data/generated_files")

    def process(
        self,
        message: str,
        account_email: str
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

        title = "Documento BRLOX AI"
        content = message.strip()

        file_path = generate_word(
            title,
            content,
            str(self.output_dir)
        )

        file_id = save_generated_file(
            account_email=account_email,
            file_name="documento_brlox.docx",
            file_path=str(Path(file_path).resolve()),
            file_type="docx"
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