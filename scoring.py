"""Score job listings using Google Gemini."""

import json
import os
import re
from typing import Any

import google.generativeai as genai
from google.generativeai.types import GenerationConfig


_RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "score": {"type": "integer"},
        "reasoning": {"type": "string"},
        "english_workplace": {"type": "boolean"},
        "visa_sponsorship_likely": {"type": "boolean"},
        "seniority_match": {"type": "boolean"},
        "red_flags": {
            "type": "array",
            "items": {"type": "string"},
        },
    },
    "required": [
        "score",
        "reasoning",
        "english_workplace",
        "visa_sponsorship_likely",
        "seniority_match",
        "red_flags",
    ],
}

_FALLBACK_RESULT: dict[str, Any] = {
    "score": 0,
    "reasoning": "parse error",
    "english_workplace": False,
    "visa_sponsorship_likely": False,
    "seniority_match": False,
    "red_flags": ["Could not parse Gemini response"],
}

_client_initialised = False


def _init_client() -> None:
    global _client_initialised
    if _client_initialised:
        return
    api_key = os.environ.get("GOOGLE_API_KEY", "")
    if not api_key:
        raise EnvironmentError(
            "[scoring] GOOGLE_API_KEY must be set in your .env"
        )
    genai.configure(api_key=api_key)
    _client_initialised = True


def _strip_markdown_fences(text: str) -> str:
    """Remove ```json ... ``` wrappers that models sometimes add."""
    text = text.strip()
    text = re.sub(r"^```[a-z]*\n?", "", text)
    text = re.sub(r"\n?```$", "", text)
    return text.strip()


def score_job(job: dict[str, Any], config: dict[str, Any]) -> dict[str, Any]:
    """Send a job to Gemini and return a scored result dict.

    Returns a dict with keys: score, reasoning, english_workplace,
    visa_sponsorship_likely, seniority_match, red_flags.
    Falls back to a zero-score result on any error.
    """
    _init_client()

    model_name: str = config.get("gemini_model", "gemini-2.0-flash")
    prompt_template: str = config.get("gemini_prompt", "")

    prompt = prompt_template.format(
        title=job.get("title", ""),
        company=job.get("company", ""),
        location=job.get("location", ""),
        description=(job.get("description", "") or "")[:3000],
    )

    try:
        model = genai.GenerativeModel(
            model_name=model_name,
            generation_config=GenerationConfig(
                response_mime_type="application/json",
                response_schema=_RESPONSE_SCHEMA,
                temperature=0.2,
            ),
        )
        response = model.generate_content(prompt)
        raw = response.text or ""
    except Exception as exc:
        print(f"\n[scoring] ERROR calling Gemini for '{job.get('title')}': {exc}")
        return {**_FALLBACK_RESULT, "reasoning": f"Gemini error: {exc}"}

    # Defensive parse
    try:
        cleaned = _strip_markdown_fences(raw)
        result = json.loads(cleaned)
        # Coerce score to int in case Gemini returns a float
        result["score"] = int(result.get("score", 0))
        result.setdefault("red_flags", [])
        return result
    except (json.JSONDecodeError, ValueError, TypeError) as exc:
        print(f"\n[scoring] WARNING: Could not parse response for '{job.get('title')}': {exc}")
        print(f"[scoring] Raw response snippet: {raw[:200]}")
        return {**_FALLBACK_RESULT}
