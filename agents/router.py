import re
from pathlib import Path

from agents.assistant import AssistantAgent
from agents.calculator import CalculatorAgent
from agents.web_agent import WebAgent
from agents.reminder import ReminderAgent
from agents.document_agent import DocumentAgent
from memory.generated_file_store import get_latest_generated_file
from memory.pending_document_store import get_pending_document

class Router:

    def __init__(self):
        self.assistant = AssistantAgent()
        self.calculator = CalculatorAgent()
        self.web_agent = WebAgent()
        self.reminder = ReminderAgent()
        self.document_agent = DocumentAgent()

    def process(
        self,
        message,
        session_key,
        tone="Profesional",
        agent_name="BRLOX AI",
        profile=None,
        conversation_id="",
        language="Auto",
        account_email="",
        user_message=None
    ):
        message_lower = message.lower()

        document_message = (
            user_message if user_message is not None else message
        )
        document_message_lower = document_message.lower()

        document_action = re.search(
            r"^\s*(?:brlox[\s,!:]*)?"
            r"(?:crea|genera|hazme|créame|creame|"
            r"create|generate|crée|cree|génère|genere)"
            r"\b",
            document_message_lower
        ) is not None

        word_requested = any(
            term in document_message_lower
            for term in [
                "word",
                ".docx",
                "documento de word",
            ]
        )

        # Detectar solicitudes explícitas de recuperación documental.
        recovery_action = re.search(
            r"^\s*(?:brlox[\s,!:]*)?"
            r"(?:recupera|recuperar|descarga|descargar|"
            r"retrieve|download|récupère|recupere|télécharge|telecharge)"
            r"\b",
            document_message_lower
        ) is not None

        recovery_requested = recovery_action and word_requested


        if recovery_requested:
            if not account_email or not conversation_id:
                return {
                    "assistant": "Necesitas una sesión y conversación válidas para recuperar documentos.",
                    "file": None
                }

            file_record = get_latest_generated_file(
                account_email=account_email,
                conversation_id=conversation_id
            )

            if not file_record:
                return {
                    "assistant": "No he encontrado documentos Word en esta conversación.",
                    "file": None
                }

            # Validar que el archivo existe y está en el directorio autorizado.
            allowed_dir = getattr(
                self,
                "generated_files_dir",
                Path("data/generated_files")
            ).resolve()
            file_path = Path(file_record["file_path"]).resolve()

            if (
                not file_path.is_relative_to(allowed_dir)
                or not file_path.is_file()
            ):
                return {
                    "assistant": (
                        "He encontrado el registro del documento, "
                        "pero el archivo ya no está disponible para descargar."
                    ),
                    "file": None
                }

            file_id = file_record["id"]

            return {
                "assistant": "He recuperado el último documento Word de esta conversación.",
                "file": {
                    "id": file_id,
                    "name": file_record["file_name"],
                    "type": file_record["file_type"],
                    "download_url": f"/files/download/{file_id}"
                }
            }

        # Detectar respuestas a solicitudes documentales pendientes.
        pending_document = None

        if session_key and account_email and conversation_id:
            pending_document = get_pending_document(
                session_key,
                account_email,
                conversation_id,
            )

        if pending_document is not None:
            return self.document_agent.process(
                document_message,
                account_email,
                conversation_id=conversation_id,
                session_key=session_key,
            )

        if document_action and word_requested and account_email:
            return self.document_agent.process(
                user_message if user_message is not None else message,
                account_email,
                conversation_id=conversation_id,
                session_key=session_key
            )

        # Seguridad: CalculatorAgent desactivado temporalmente.
        # if "calcula" in message_lower:
        #     return self.calculator.process(message)

        reminder_hint = any(term in message_lower for term in [
            "avísame",
            "avisame",
            "recuérdame",
            "recuerdame",
            "recordatorio",
            "remind me",
            "reminder",
            "rappelle-moi",
            "rappelle moi",
        ])

        temporal_hint = re.search(
            r"\b("
            r"minuto|minutos|minute|minutes|"
            r"hora|horas|hour|hours|heure|heures|"
            r"mañana|manana|tomorrow|demain|"
            r"lunes|martes|miércoles|miercoles|jueves|viernes|sábado|sabado|domingo|"
            r"monday|tuesday|wednesday|thursday|friday|saturday|sunday|"
            r"lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche"
            r")\b",
            message_lower
        ) is not None

        reminder_context_hint = any(term in message_lower for term in [
            "que no se me olvide",
            "no quiero olvidarme",
            "tengo que",
            "necesito acordarme",
            "acuérdate",
            "acuerdate",
            "don't let me forget",
            "do not let me forget",
            "i need to remember",
            "je dois penser",
            "ne pas oublier",
        ])

        has_pending_reminder = (
            self.reminder.has_pending_clarification(session_key)
        )

        if (
            has_pending_reminder
            or reminder_hint
            or temporal_hint
        ):
            reminder_response = self.reminder.process(
                message,
                session_key,
                language
            )

            if reminder_response:
                return reminder_response

        if any(term in message_lower for term in [
            "noticias",
            "news",
            "actualités",
            "actualites"
        ]):
            return self.web_agent.process(message)

        current_intent = any(term in message_lower for term in [
            "qué hay de nuevo",
            "que hay de nuevo",
            "qué está pasando",
            "que esta pasando",
            "lo último",
            "lo ultimo",
            "novedades",
            "actualidad",
            "hoy"
        ])

        technology_topic = any(term in message_lower for term in [
            "tecnología",
            "tecnologia",
            "inteligencia artificial",
            "openai",
            "chatgpt",
            "gemini",
            "copilot"
        ])

        economy_topic = any(term in message_lower for term in [
            "economía",
            "economia",
            "económica",
            "economica",
            "económicas",
            "economicas",
            "económico",
            "economico",
            "económicos",
            "economicos"
        ])

        ia_topic = re.search(
            r"\bia\b",
            message_lower
        ) is not None

        if current_intent and (
            technology_topic
            or ia_topic
            or economy_topic
        ):
            return self.web_agent.process(
                f"noticias {message}"
            )

        if any(word in message_lower for word in [
            "deportes",
            "deportivo",
            "deportiva",
            "deportivos",
            "deportivas",
            "fútbol",
            "futbol"
        ]):
            return self.web_agent.process(
                f"noticias deportivas {message}"
            )

        if "busca" in message_lower:
            return self.web_agent.process(message)


        return self.assistant.process(
            message,
            session_key,
            tone,
            agent_name,
            profile,
            conversation_id
        )