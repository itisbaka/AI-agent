"""Google Gemini client wrapper for structured JSON outputs.

Uses Gemini's native JSON mode (response_mime_type="application/json")
so we don't have to strip markdown fences from the output.
"""
import json
import os

import google.generativeai as genai

# Gemini 2.5 Flash — fast, cheap, plenty smart for classification + extraction.
MODEL_NAME = "gemini-2.5-flash"

_configured = False


def _ensure_configured() -> None:
    """Lazy one-time configure so import doesn't fail without a key."""
    global _configured
    if not _configured:
        api_key = os.environ.get("GEMINI_API_KEY")
        if not api_key:
            raise RuntimeError(
                "GEMINI_API_KEY is not set. "
                "Copy backend/.env.example to backend/.env and add your key."
            )
        genai.configure(api_key=api_key)
        _configured = True


def call_llm_json(system_prompt: str, user_prompt: str, max_tokens: int = 1024) -> dict:
    """Call Gemini with a system + user prompt and parse the JSON response.

    Raises ValueError if the response isn't valid JSON.
    """
    _ensure_configured()

    model = genai.GenerativeModel(
        model_name=MODEL_NAME,
        system_instruction=system_prompt,
    )
    response = model.generate_content(
        user_prompt,
        generation_config={
            "response_mime_type": "application/json",
            "max_output_tokens": max_tokens,
            "temperature": 0.2,
        },
    )

    raw = response.text or ""
    try:
        return json.loads(raw)
    except json.JSONDecodeError as e:
        raise ValueError(
            f"Gemini did not return valid JSON. First 500 chars: {raw[:500]}"
        ) from e
