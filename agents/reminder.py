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

LANGUAGE_MAP = {
    "Español": "es",
    "English": "en",
    "Français": "fr",
    "es": "es",
    "en": "en",
    "fr": "fr",
}


def resolve_response_language(language, result):
    selected_language = LANGUAGE_MAP.get(language)

    if selected_language:
        return selected_language

    if language == "Auto":
        detected_language = result.get("detected_language")

        if detected_language in ("es", "en", "fr"):
            return detected_language

    return "es"

REMINDER_TEXTS = {
    "es": {
        "temporary_error": (
            "No puedo interpretar el recordatorio en este momento. "
            "Int\u00e9ntalo de nuevo dentro de unos minutos."
        ),
        "missing_message": (
            "No he podido identificar qu\u00e9 quieres que te recuerde. "
            "\u00bfPuedes indic\u00e1rmelo de otra forma?"
        ),
        "when_question": "\u00bfCu\u00e1ndo quieres que te lo recuerde?",
        "too_long": (
            "El texto del recordatorio es demasiado largo. "
            "Res\u00famelo en menos de 500 caracteres."
        ),
        "invalid_datetime": (
            "No he podido interpretar la fecha del recordatorio. "
            "Ind\u00edcame nuevamente cu\u00e1ndo quieres recibirlo."
        ),
        "missing_timezone": (
            "No he podido identificar la zona horaria. "
            "Ind\u00edcame nuevamente cu\u00e1ndo quieres recibirlo."
        ),
        "past_datetime": (
            "La fecha del recordatorio debe estar en el futuro. "
            "\u00bfCu\u00e1ndo quieres que te lo recuerde?"
        ),
        "too_far": (
            "Por seguridad, el recordatorio no puede superar un a\u00f1o. "
            "Indica una fecha dentro de los pr\u00f3ximos 365 d\u00edas."
        ),
        "confirmation": (
            "Perfecto. Te recordar\u00e9: {message}, "
            "el {datetime}."
        ),
        "datetime_format": "%d/%m/%Y a las %H:%M",
    },
    "en": {
        "temporary_error": (
            "I cannot interpret the reminder right now. "
            "Please try again in a few minutes."
        ),
        "missing_message": (
            "I could not identify what you want me to remind you about. "
            "Could you phrase it differently?"
        ),
        "when_question": "When would you like me to remind you?",
        "too_long": (
            "The reminder text is too long. "
            "Please shorten it to fewer than 500 characters."
        ),
        "invalid_datetime": (
            "I could not interpret the reminder date. "
            "Please tell me again when you want to receive it."
        ),
        "missing_timezone": (
            "I could not identify the time zone. "
            "Please tell me again when you want to receive it."
        ),
        "past_datetime": (
            "The reminder date must be in the future. "
            "When would you like me to remind you?"
        ),
        "too_far": (
            "For safety, reminders cannot be scheduled more than one year ahead. "
            "Choose a date within the next 365 days."
        ),
        "confirmation": (
            "Perfect. I will remind you: {message}, "
            "on {datetime}."
        ),
        "datetime_format": "%d/%m/%Y at %H:%M",
    },
    "fr": {
        "temporary_error": (
            "Je ne peux pas interpr\u00e9ter le rappel pour le moment. "
            "R\u00e9essayez dans quelques minutes."
        ),
        "missing_message": (
            "Je n'ai pas pu identifier ce que vous souhaitez retenir. "
            "Pouvez-vous le formuler autrement ?"
        ),
        "when_question": (
            "Quand souhaitez-vous que je vous le rappelle ?"
        ),
        "too_long": (
            "Le texte du rappel est trop long. "
            "R\u00e9sumez-le en moins de 500 caract\u00e8res."
        ),
        "invalid_datetime": (
            "Je n'ai pas pu interpr\u00e9ter la date du rappel. "
            "Indiquez-moi \u00e0 nouveau quand vous souhaitez le recevoir."
        ),
        "missing_timezone": (
            "Je n'ai pas pu identifier le fuseau horaire. "
            "Indiquez-moi \u00e0 nouveau quand vous souhaitez recevoir le rappel."
        ),
        "past_datetime": (
            "La date du rappel doit \u00eatre dans le futur. "
            "Quand souhaitez-vous que je vous le rappelle ?"
        ),
        "too_far": (
            "Pour des raisons de s\u00e9curit\u00e9, un rappel ne peut pas "
            "d\u00e9passer un an. Choisissez une date dans les 365 prochains jours."
        ),
        "confirmation": (
            "Parfait. Je vous rappellerai : {message}, "
            "le {datetime}."
        ),
        "datetime_format": "%d/%m/%Y \u00e0 %H:%M",
    },
}


def reminder_text(response_language, key):
    language_texts = REMINDER_TEXTS.get(
        response_language,
        REMINDER_TEXTS["es"],
    )

    return language_texts[key]

class ReminderAgent:

    def has_pending_clarification(self, session_key):
        pending = get_pending_clarification(session_key)
        return pending is not None

    def process(self, message, session_key, language="Auto"):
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
            result = extract_reminder_intent(
                message,
                language
            )

        if not isinstance(result, dict):
            return None

        response_language = resolve_response_language(
            language,
            result
        )

        intent = result.get("intent")

        if intent == "not_a_reminder":
            return None

        if intent == "error":
            return reminder_text(
                response_language,
                "temporary_error"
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
                return reminder_text(
                    response_language,
                    "missing_message"
                )

            if (
                not isinstance(clarification_question, str)
                or not clarification_question.strip()
            ):
                clarification_question = reminder_text(
                    response_language,
                    "when_question"
                )

            if language != "Auto":
                clarification_question = reminder_text(
                    response_language,
                    "when_question"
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
            return reminder_text(
                response_language,
                "missing_message"
            )

        reminder_message = reminder_message.strip()

        if len(reminder_message) > MAX_REMINDER_LENGTH:
            return reminder_text(
                response_language,
                "too_long"
            )

        if not isinstance(remind_at_text, str):
            return reminder_text(
                response_language,
                "when_question"
            )

        try:
            remind_at = datetime.fromisoformat(
                remind_at_text.replace("Z", "+00:00")
            )
        except ValueError:
            return reminder_text(
                response_language,
                "invalid_datetime"
            )

        if remind_at.tzinfo is None:
            return reminder_text(
                response_language,
                "missing_timezone"
            )

        remind_at_madrid = remind_at.astimezone(MADRID_TIMEZONE)
        now_madrid = datetime.now(MADRID_TIMEZONE)

        if remind_at_madrid <= now_madrid:
            return reminder_text(
                response_language,
                "past_datetime"
            )

        if remind_at_madrid > now_madrid + timedelta(
            days=MAX_REMINDER_DAYS
        ):
            return reminder_text(
                response_language,
                "too_far"
            )

        remind_at_timestamp = int(remind_at_madrid.timestamp())

        save_reminder(
            session_key,
            reminder_message,
            remind_at_timestamp
        )

        if resolving_pending:
            delete_pending_clarification(session_key)

        datetime_format = reminder_text(
            response_language,
            "datetime_format"
        )

        formatted_datetime = remind_at_madrid.strftime(
            datetime_format
        )

        confirmation_template = reminder_text(
            response_language,
            "confirmation"
        )

        return confirmation_template.format(
            message=reminder_message,
            datetime=formatted_datetime
        )
