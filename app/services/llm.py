"""
LLM abstraction — swap between Gemini, OpenAI, and Mistral.
Provider is read from agency_context.json (set via the UI settings),
falling back to the LLM_PROVIDER env var, then defaulting to gemini.
"""

import json
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

CONTEXT_FILE = Path("agency_context.json")


def _active_provider() -> str:
    """UI setting takes priority over .env."""
    if CONTEXT_FILE.exists():
        try:
            ctx = json.loads(CONTEXT_FILE.read_text())
            p = ctx.get("llm_provider", "").strip().lower()
            if p in ("gemini", "openai", "mistral"):
                return p
        except Exception:
            pass
    return os.getenv("LLM_PROVIDER", "gemini").lower().strip()


def generate(prompt: str) -> str:
    """Send a prompt to the configured LLM and return the text response."""
    provider = _active_provider()

    if provider == "openai":
        return _openai(prompt)
    elif provider == "mistral":
        return _mistral(prompt)
    else:
        return _gemini(prompt)


def _gemini(prompt: str) -> str:
    from google import genai
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    response = client.models.generate_content(model="gemini-1.5-flash", contents=prompt)
    return response.text.strip()


def _openai(prompt: str) -> str:
    from openai import OpenAI
    client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    response = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
    )
    return response.choices[0].message.content.strip()


def _mistral(prompt: str) -> str:
    from mistralai import Mistral
    client = Mistral(api_key=os.environ["MISTRAL_API_KEY"])
    model = os.getenv("MISTRAL_MODEL", "mistral-small-latest")
    response = client.chat.complete(
        model=model,
        messages=[{"role": "user", "content": prompt}],
    )
    return response.choices[0].message.content.strip()
