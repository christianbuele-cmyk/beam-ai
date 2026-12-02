from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from agents.llm_agent import (
    extract_reminder_intent,
    resolve_reminder_clarification,
)
from memory.pending_reminder_store import (
    delete_pending_clarification,
    get_pending_clarification,
    save_pending_clarification,
)
from memory.reminder_store import save_reminder


MADRID_TIMEZONE = ZoneInfo("Europe/Madrid")
MAX_REMINDER_LENGTH = 500
MAX_REMINDER_DAYS = 365


class ReminderAgent:

    def has_pending_clarification(self, session_key):
        pending = get_pending_clarification(session_key)
        return pending is not None

    def process(self, message, session_key):
        pending = get_pending_clarification(session_key)
        resolving_pending = pending is not None

        if resolving_pending:
            result = resolve_reminder_clarification(
                pending["original_message"],
                pending["reminder_message"],
                pending["clarification_question"],
                message,
            )
        else:
            result = extract_reminder_intent(message)

        if not isinstance(result, dict):
            return None

        intent = result.get("intent")

        if intent == "not_a_reminder":
            return None

        if intent == "error":
            return (
                "No puedo interpretar el recordatorio en este momento. "
                "Inténtalo de nuevo dentro de unos minutos."
            )

        if intent != "create_reminder":
            return None

        reminder_message = result.get("message")
        remind_at_text = result.get("remind_at")
        needs_clarification = result.get("needs_clarification")
        clarification_question = result.get("clarification_question")

        if needs_clarification:
            if (
                not isinstance(reminder_message, str)
                or not reminder_message.strip()
            ):
                return (
                    "No he podido identificar qué quieres que te recuerde. "
                    "¿Puedes indicármelo de otra forma?"
                )

            if (
                not isinstance(clarification_question, str)
                or not clarification_question.strip()
            ):
                clarification_question = (
                    "¿Cuándo quieres que te lo recuerde?"
                )

            original_message = (
                pending["original_message"]
                if resolving_pending
                else message
            )

            save_pending_clarification(
                session_key,
                original_message,
                reminder_message.strip(),
                clarification_question.strip(),
            )

            return clarification_question.strip()

        if (
            not isinstance(reminder_message, str)
            or not reminder_message.strip()
        ):
            return (
                "No he podido identificar qué quieres que te recuerde. "
                "¿Puedes indicármelo de otra forma?"
            )

        reminder_message = reminder_message.strip()

        if len(reminder_message) > MAX_REMINDER_LENGTH:
            return (
                "El texto del recordatorio es demasiado largo. "
                "Resúmelo en menos de 500 caracteres."
            )

        if not isinstance(remind_at_text, str):
            return "¿Cuándo quieres que te lo recuerde?"

        try:
            remind_at = datetime.fromisoformat(
                remind_at_text.replace("Z", "+00:00")
            )
        except ValueError:
            return (
                "No he podido interpretar la fecha del recordatorio. "
                "Indícame nuevamente cuándo quieres recibirlo."
            )

        if remind_at.tzinfo is None:
            return (
                "No he podido identificar la zona horaria. "
                "Indícame nuevamente cuándo quieres recibirlo."
            )

        remind_at_madrid = remind_at.astimezone(MADRID_TIMEZONE)
        now_madrid = datetime.now(MADRID_TIMEZONE)

        if remind_at_madrid <= now_madrid:
            return (
                "La fecha del recordatorio debe estar en el futuro. "
                "¿Cuándo quieres que te lo recuerde?"
            )

        if remind_at_madrid > now_madrid + timedelta(
            days=MAX_REMINDER_DAYS
        ):
            return (
                "Por seguridad, el recordatorio no puede superar un año. "
                "Indica una fecha dentro de los próximos 365 días."
            )

        remind_at_timestamp = int(remind_at_madrid.timestamp())

        save_reminder(
            session_key,
            reminder_message,
            remind_at_timestamp
        )

        if resolving_pending:
            delete_pending_clarification(session_key)

        formatted_datetime = remind_at_madrid.strftime(
            "%d/%m/%Y a las %H:%M"
        )

        return (
            f"Perfecto. Te recordaré {reminder_message} "
            f"el {formatted_datetime}."
        )
