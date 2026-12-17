"""
Thin wrapper around two free LLM APIs so the rest of the code doesn't care
which one you're using. Plain `requests` calls — no SDKs, no LangChain.

Set LLM_PROVIDER in .env to "groq" (default) or "gemini".
"""
import json
import os

import requests
from dotenv import load_dotenv

load_dotenv()

PROVIDER = os.getenv("LLM_PROVIDER", "groq").lower()

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODEL = "openai/gpt-oss-120b"

GEMINI_MODEL = "gemini-1.5-flash"
GEMINI_URL = (
    f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"
)


class LLMError(RuntimeError):
    pass


def call_llm(system_prompt: str, user_prompt: str, json_mode: bool = False) -> str:
    """
    Sends one chat completion request and returns the model's text reply.
    If json_mode=True, asks the provider to constrain output to valid JSON
    (still validate/parse it yourself — don't trust blindly).
    """
    if PROVIDER == "groq":
        return _call_groq(system_prompt, user_prompt, json_mode)
    elif PROVIDER == "gemini":
        return _call_gemini(system_prompt, user_prompt, json_mode)
    else:
        raise LLMError(f"Unknown LLM_PROVIDER '{PROVIDER}' — use 'groq' or 'gemini'")


def _call_groq(system_prompt: str, user_prompt: str, json_mode: bool) -> str:
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise LLMError("GROQ_API_KEY is not set. Get a free key at https://console.groq.com/keys")

    payload = {
        "model": GROQ_MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.2,
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}

    resp = requests.post(
        GROQ_URL,
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json=payload,
        timeout=60,
    )
    if resp.status_code != 200:
        raise LLMError(f"Groq API error {resp.status_code}: {resp.text[:500]}")
    data = resp.json()
    return data["choices"][0]["message"]["content"]


def _call_gemini(system_prompt: str, user_prompt: str, json_mode: bool) -> str:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise LLMError(
            "GEMINI_API_KEY is not set. Get a free key at https://aistudio.google.com/apikey"
        )

    payload = {
        "system_instruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": {"temperature": 0.2},
    }
    if json_mode:
        payload["generationConfig"]["response_mime_type"] = "application/json"

    resp = requests.post(
        GEMINI_URL,
        params={"key": api_key},
        json=payload,
        timeout=60,
    )
    if resp.status_code != 200:
        raise LLMError(f"Gemini API error {resp.status_code}: {resp.text[:500]}")
    data = resp.json()
    return data["candidates"][0]["content"]["parts"][0]["text"]


def call_llm_json(system_prompt: str, user_prompt: str) -> dict:
    """Calls the LLM in JSON mode and parses the result, with one retry on bad JSON."""
    raw = call_llm(system_prompt, user_prompt, json_mode=True)
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        # one repair attempt: ask the model to fix its own output
        fix_prompt = f"This is not valid JSON, return ONLY corrected valid JSON for it:\n\n{raw}"
        raw2 = call_llm("You fix malformed JSON. Output only JSON, nothing else.", fix_prompt, json_mode=True)
        return json.loads(raw2)
