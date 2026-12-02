from typing import Literal

from google import genai
from google.genai import types
from pydantic import BaseModel, Field

from app.core.config import settings


class LLMOut(BaseModel):
    intent: Literal["chat", "recommend", "order_request", "order_cancel"]
    reply: str
    product_query: str | None = None
    product_id: int | None = None
    quantity: int = Field(default=1, ge=1, le=20)


_client = None


def ask(system: str, history: list[tuple[str, str]]) -> LLMOut:
    """history : [("user"|"model", texte), ...] ; le dernier élément est le message du client."""
    global _client
    if _client is None:
        _client = genai.Client(
            api_key=settings.GEMINI_API_KEY,
            http_options=types.HttpOptions(api_version="v1beta"),
        )
    while history and history[0][0] != "user":
        history = history[1:]
    contents = [
        types.Content(role=role, parts=[types.Part.from_text(text=t)]) for role, t in history
    ]
    resp = _client.models.generate_content(
        model=settings.GEMINI_MODEL,
        contents=contents,
        config=types.GenerateContentConfig(
            system_instruction=system,
            response_mime_type="application/json",
            response_schema=LLMOut,
            temperature=0.4,
        ),
    )
    return resp.parsed or LLMOut.model_validate_json(resp.text)