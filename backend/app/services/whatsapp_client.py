import logging

import httpx

from app.core.config import settings

log = logging.getLogger(__name__)


def send_text(to: str, body: str) -> str | None:
    """Envoie un texte via l'API Cloud. Sans token (mode dev) : log seulement. Lève RuntimeError en cas d'échec."""
    if not settings.WHATSAPP_TOKEN or not settings.WHATSAPP_PHONE_ID:
        log.info("[WA DEV] -> %s : %s", to, body)
        return None
    url = f"https://graph.facebook.com/{settings.WHATSAPP_API_VERSION}/{settings.WHATSAPP_PHONE_ID}/messages"
    try:
        r = httpx.post(
            url,
            headers={"Authorization": f"Bearer {settings.WHATSAPP_TOKEN}"},
            json={"messaging_product": "whatsapp", "to": to, "type": "text", "text": {"body": body[:4000]}},
            timeout=15,
        )
        print("META RESPONSE:", r.status_code, r.text)
        r.raise_for_status()
        return r.json()["messages"][0]["id"]
    except Exception as e:
        raise RuntimeError(f"Envoi WhatsApp impossible : {e}") from e