import json
from functools import lru_cache
from typing import Iterable

from google import genai
from google.genai import types

from app.core.settings import settings
from app.schemas.llm import LLMParsedResponse


def build_llm_classification_prompt(
    ticket_text: str,
    baseline_prediction: str,
    confidence: float,
    allowed_categories: Iterable[str] = settings.CATEGORIES,
) -> str:
    categories_text = "\n".join(f"- {cat}" for cat in allowed_categories)

    return f"""
You are assisting an Arabic support ticket classification system.

Allowed categories:
{categories_text}

Ticket text:
\"\"\"{ticket_text}\"\"\"

Baseline predicted category:
{baseline_prediction}

Baseline confidence:
{confidence}

Return valid JSON only in this format:
{{
  "suggested_category": "one of the allowed categories",
  "reasoning": "short explanation"
}}
""".strip()


def parse_llm_response(raw_text: str) -> LLMParsedResponse:
    data = json.loads(raw_text)

    suggested_category = data["suggested_category"]
    reasoning = data["reasoning"]

    if suggested_category not in settings.CATEGORIES:
        raise ValueError(f"Invalid category returned by LLM: {suggested_category}")

    return LLMParsedResponse(
        suggested_category=suggested_category,
        reasoning=reasoning,
    )

@lru_cache(maxsize=1)
def _get_client() -> genai.Client:
    """Create the Gemini client once and reuse it for every request."""
    api_key = settings.GEMINI_API_KEY.get_secret_value()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not set")

    return genai.Client(
        api_key=api_key,
        # The SDK expects milliseconds.
        http_options=types.HttpOptions(timeout=int(settings.LLM_TIMEOUT_SECONDS * 1000)),
    )


def _response_schema() -> types.Schema:
    """Force the reply to be JSON whose category is one of ours (a guardrail)."""
    return types.Schema(
        type=types.Type.OBJECT,
        properties={
            "suggested_category": types.Schema(
                type=types.Type.STRING,
                enum=list(settings.CATEGORIES),
            ),
            "reasoning": types.Schema(type=types.Type.STRING),
        },
        required=["suggested_category", "reasoning"],
    )


def call_llm_provider(prompt: str) -> str:
    """Ask Gemini for a second opinion and return its raw JSON reply."""
    response = _get_client().models.generate_content(
        model=settings.LLM_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            temperature=0,
            response_mime_type="application/json",
            response_schema=_response_schema(),
        ),
    )
    return response.text