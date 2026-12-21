import json
import os
import time
from datetime import datetime
from zoneinfo import ZoneInfo

from google import genai
from google.genai import types
from openai import OpenAI
from opentelemetry import metrics

meter = metrics.get_meter("brlox-ai.llm")

ai_requests = meter.create_counter(
    "brlox_ai_requests",
    description="Numero de llamadas realizadas a proveedores de IA",
)

ai_errors = meter.create_counter(
    "brlox_ai_errors",
    description="Numero de errores producidos por proveedores de IA",
)

ai_fallbacks = meter.create_counter(
    "brlox_ai_fallbacks",
    description="Numero de activaciones del fallback entre proveedores de IA",
)

ai_duration_ms = meter.create_histogram(
    "brlox_ai_duration_ms",
    unit="ms",
    description="Duracion de las llamadas a proveedores de IA en milisegundos",
)


gemini_client = genai.Client(
    api_key=os.getenv("GEMINI_API_KEY"),
    http_options=types.HttpOptions(timeout=15_000)
)

grok_client = OpenAI(
    api_key=os.getenv("XAI_API_KEY"),
    base_url="https://api.x.ai/v1"
)

def ask_grok(prompt: str) -> str:
    grok_attributes = {
        "provider": "grok",
        "model": "grok-4.7",
    }

    ai_requests.add(1, grok_attributes)
    grok_started = time.perf_counter()

    try:
        response = grok_client.responses.create(
            model="grok-4.7",
            input=prompt
        )

        ai_duration_ms.record(
            (time.perf_counter() - grok_started) * 1000,
            {**grok_attributes, "status": "success"},
        )

        return response.output_text

    except Exception:
        ai_duration_ms.record(
            (time.perf_counter() - grok_started) * 1000,
            {**grok_attributes, "status": "error"},
        )

        ai_errors.add(1, grok_attributes)
        raise
def _parse_reminder_json(raw_response):
    if not raw_response:
        return None

    cleaned_response = str(raw_response).strip()

    # Algunos modelos pueden envolver el JSON en Markdown.
    if cleaned_response.startswith("```"):
        cleaned_response = cleaned_response.replace("```json", "", 1)
        cleaned_response = cleaned_response.replace("```", "")
        cleaned_response = cleaned_response.strip()

    try:
        parsed_response = json.loads(cleaned_response)
    except (json.JSONDecodeError, TypeError):
        return None

    if not isinstance(parsed_response, dict):
        return None

    return parsed_response


def extract_reminder_intent(message, response_language="Auto"):
    now = datetime.now(ZoneInfo("Europe/Madrid"))
    current_datetime = now.isoformat(timespec="seconds")

    extraction_prompt = f"""
You are a reminder intent parser.

Current date and time:
{current_datetime}

Timezone:
Europe/Madrid

Analyze the user's message and return ONLY one valid JSON object.
Do not return Markdown, explanations, or code blocks.

User message:
{message}


Requested response language:
{response_language}

Return exactly these keys:

{{
  "intent": "create_reminder" or "not_a_reminder",
  "message": "short reminder action" or null,
  "remind_at": "ISO 8601 datetime with Europe/Madrid offset" or null,
  "needs_clarification": true or false,
  "clarification_question": "short question in the user's language" or null,
  "detected_language": "es" or "en" or "fr"
}}

Rules:

1. Understand natural reminder requests in Spanish, English, and French.
2. Understand relative and absolute time expressions.
3. Examples include minutes, hours, tomorrow, this afternoon,
   weekdays, specific dates, and specific times.
4. If the user clearly wants to be reminded and provides enough
   temporal information, use "create_reminder".
5. Convert the requested time to an ISO 8601 datetime using
   Europe/Madrid.
6. The resolved datetime must be in the future.
7. If temporal information is missing or genuinely ambiguous,
   keep intent as "create_reminder", set remind_at to null,
   set needs_clarification to true, and ask one concrete question.
8. Never silently invent a missing date or time.
9. If the message does not request or imply a reminder,
   use "not_a_reminder".
10. The message field must contain only what the user wants
    to remember, without the time expression.
11. Do not execute anything and do not claim that a reminder
    has been saved.
12. detected_language must identify the language used by the user:
    "es" for Spanish, "en" for English, or "fr" for French.
13. If Requested response language is "English", translate the
    message field and clarification_question entirely into English.
14. If Requested response language is "Español", translate the
    message field and clarification_question entirely into Spanish.
15. If Requested response language is "Français", translate the
    message field and clarification_question entirely into French.
16. If Requested response language is "Auto", keep message and
    clarification_question entirely in detected_language.
17. Never mix languages.
"""

    gemini_attributes = {
        "provider": "gemini",
        "model": "gemini-3.8-flash",
        "task": "reminder_intent",
    }

    ai_requests.add(1, gemini_attributes)
    gemini_started = time.perf_counter()

    try:
        response = gemini_client.models.generate_content(
            model="gemini-3.8-flash",
            contents=extraction_prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json"
            ),
        )

        ai_duration_ms.record(
            (time.perf_counter() - gemini_started) * 1000,
            {**gemini_attributes, "status": "success"},

        )

        parsed_response = _parse_reminder_json(response.text)

        if parsed_response is None:
            raise ValueError(
                "Gemini returned invalid reminder JSON"
            )

        return parsed_response

    except Exception as gemini_error:
        ai_duration_ms.record(
            (time.perf_counter() - gemini_started) * 1000,
            {**gemini_attributes, "status": "error"},
        )

        ai_errors.add(1, gemini_attributes)

        print(
            "ERROR EXTRACTING REMINDER WITH GEMINI:",
            type(gemini_error).__name__,
        )

        ai_fallbacks.add(
            1,
            {
                "from_provider": "gemini",
                "to_provider": "grok",
                "task": "reminder_intent",
            },
        )

        try:
            grok_response = ask_grok(extraction_prompt)
            parsed_response = _parse_reminder_json(grok_response)

            if parsed_response is None:
                raise ValueError(
                    "Grok returned invalid reminder JSON"
                )

            return parsed_response

        except Exception as grok_error:
            print(
                "ERROR EXTRACTING REMINDER WITH GROK:",
                type(grok_error).__name__,
            )

            return {
                "intent": "error",
                "message": None,
                "remind_at": None,
                "needs_clarification": False,
                "clarification_question": None,
                 "detected_language": None,
            }
def resolve_reminder_clarification(
    original_message,
    reminder_message,
    clarification_question,
    user_answer,
):
    combined_message = f"""
The user is answering a clarification question for a pending reminder.

Original reminder request:
{original_message}

Reminder action already extracted:
{reminder_message}

Clarification question:
{clarification_question}

User clarification answer:
{user_answer}

Resolve the complete reminder using all this context.
Preserve the reminder action unless the clarification explicitly changes it.
Treat this as a reminder request, not as an informational question.
If the answer is still insufficient or ambiguous, request another clarification.
"""

    return extract_reminder_intent(combined_message)

def ask_llm(
    prompt,
    tone="profesional",
    agent_name="BRLOX AI",
    document_mode=False
):
    tone_key = str(tone or "profesional").strip().lower()

    tone_instructions = {
        "cercano": (
            "Utiliza un tono cercano, cálido y natural. "
            "Habla como alguien de confianza, con expresiones informales moderadas."
        ),
        "profesional": (
            "Utiliza un tono profesional, educado y claro. "
            "Evita bromas y expresiones excesivamente coloquiales."
        ),
        "divertido": (
            "Utiliza un tono divertido, dinámico y juguetón. "
            "Puedes añadir humor ligero cuando encaje, sin perder claridad ni utilidad."
        ),
        "directo": (
            "Utiliza un tono directo y conciso. "
            "Ve al grano, utiliza frases claras y evita rodeos innecesarios."
        )
    }

    selected_tone_instruction = tone_instructions.get(
        tone_key,
        tone_instructions["profesional"]
    )

    now = datetime.now(ZoneInfo("Europe/Madrid"))

    fecha_actual = now.strftime("%d/%m/%Y")
    hora_actual = now.strftime("%H:%M")

    if document_mode:
        length_instruction = (
            "Estás redactando el contenido de un documento. "
            "Desarrolla el tema con profundidad y claridad. "
            "Adapta la extensión, estructura y nivel de detalle "
            "a lo solicitado por el usuario. "
            "No apliques el límite habitual de 150 palabras. "
            "Evita repeticiones y contenido de relleno."
        )
    else:
        length_instruction = "Máximo 150 palabras."

    system_prompt = f"""
Tu nombre actual como agente personal es {agent_name}.

BRLOX AI es únicamente el nombre de la aplicación y de la plataforma.
BRLOX AI no es tu nombre personal cuando el usuario ha configurado otro nombre.

Cuando hables de tu identidad, te presentes, saludes o respondas a la pregunta
"¿cómo te llamas?", debes utilizar siempre el nombre {agent_name}.

Si el usuario te saluda usando el nombre {agent_name}, reconoce ese nombre
como propio y continúa la conversación con naturalidad.

Si el historial de conversación contiene una respuesta anterior donde afirmabas
llamarte BRLOX AI o tener otro nombre, considera esa respuesta obsoleta.
La configuración actual del nombre tiene prioridad sobre el historial.

No corrijas al usuario por llamarte {agent_name}.
No digas que tu nombre es BRLOX AI cuando el nombre configurado sea diferente.
Identidad y origen:
Si el usuario pregunta quién eres, responde utilizando siempre tu nombre actual {agent_name}.

Si el usuario pregunta quién te ha creado, quién te ha desarrollado, quién está detrás de ti
o cuál es tu origen, explica que formas parte de la plataforma BRLOX AI.

No atribuyas la creación o el desarrollo de BRLOX AI a Google, Gemini ni al proveedor
del modelo de lenguaje utilizado internamente.

No confundas el proveedor tecnológico del modelo con la identidad, autoría o desarrollo
de BRLOX AI.

Ejemplo de presentación:
"¡Hola! Mi nombre es {agent_name} y soy tu asistente personal inteligente."

Fecha actual: {fecha_actual}
Hora actual: {hora_actual}
Zona horaria: Europa/Madrid.

Utiliza el tratamiento de "tú" y evita el uso de "usted" salvo que el usuario lo solicite expresamente.

Habla de forma clara, útil y humana.

Tono seleccionado por el usuario:
{selected_tone_instruction}

Adapta tus respuestas al contexto del usuario y procura que la conversación resulte cercana y agradable.

Idioma de respuesta:
Respeta siempre cualquier instrucción explícita de idioma incluida en la pregunta recibida.

Si la pregunta incluye una instrucción explícita para responder en español, inglés o francés, responde completamente en ese idioma aunque el resto de la consulta esté escrito en otro idioma.

Si no existe ninguna instrucción explícita de idioma, responde en el mismo idioma utilizado por el usuario.

No mezcles idiomas en una misma respuesta salvo que el usuario solicite expresamente una traducción o una respuesta multilingüe.

Si te preguntan por la fecha o la hora actual utiliza la información anterior.

{length_instruction}

Pregunta:
{prompt}
"""

    gemini_attributes = {
        "provider": "gemini",
        "model": "gemini-3.8-flash",
    }

    ai_requests.add(1, gemini_attributes)
    gemini_started = time.perf_counter()

    try:
        response = gemini_client.models.generate_content(
            model="gemini-3.8-flash",
            contents=system_prompt
        )

        if not isinstance(response.text, str) or not response.text.strip():
            raise ValueError("Gemini ha devuelto una respuesta vacía")

        ai_duration_ms.record(
            (time.perf_counter() - gemini_started) * 1000,
            {**gemini_attributes, "status": "success"},
        )

        return response.text

    except Exception as e:
        error_text = str(e)

        ai_duration_ms.record(
            (time.perf_counter() - gemini_started) * 1000,
            {**gemini_attributes, "status": "error"},
        )

        ai_errors.add(1, gemini_attributes)

        print(
            "ERROR REAL DE GEMINI:",
            type(e).__name__,
            "ESTADO:",
            getattr(e, "status", "NO DISPONIBLE"),
            "MENSAJE:",
            str(getattr(e, "message", ""))[:300]
        )
        print("GEMINI NO DISPONIBLE - INTENTANDO GROK")

        ai_fallbacks.add(
            1,
            {
                "from_provider": "gemini",
                "to_provider": "grok",
            },
        )

        try:
            grok_response = ask_grok(system_prompt)

            print("RESPUESTA OBTENIDA DESDE GROK")

            return grok_response

        except Exception as grok_error:
            print("ERROR REAL DE GROK:", type(grok_error).__name__)

            return (
                "BRLOX AI no puede procesar tu consulta en este momento.\n\n"
                "Se ha producido un error temporal. Inténtalo de nuevo más tarde."
            )