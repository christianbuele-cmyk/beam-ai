import re
import time

from memory.reminder_store import save_reminder


class ReminderAgent:

    def process(self, message, session_key):
        message_lower = message.lower().strip()

        match = re.search(
            r"(?:av[ií]same|recu[eé]rdame)\s+en\s+(\d+)\s+minutos?\s+(?:que\s+)?(.+)",
            message_lower
        )

        if not match:
            return None

        minutes = int(match.group(1))
        reminder_message = match.group(2).strip()

        if minutes < 1 or minutes > 10080:
            return None

        remind_at = int(time.time()) + (minutes * 60)

        save_reminder(
            session_key,
            reminder_message,
            remind_at
        )

        return (
            f"Perfecto. Te recordaré en {minutes} "
            f"{'minuto' if minutes == 1 else 'minutos'}: "
            f"{reminder_message}."
        )