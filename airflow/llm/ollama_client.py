from __future__ import annotations

import json
import os
from typing import Any

import requests


def get_ollama_model() -> str | None:
    return os.getenv("OLLAMA_MODEL")


def get_ollama_base_url() -> str:
    return os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")


def ollama_available() -> bool:
    return bool(get_ollama_model())


def chat_json(*, system_prompt: str, user_prompt: str) -> dict[str, Any]:
    model = get_ollama_model()
    if not model:
        raise RuntimeError("OLLAMA_MODEL is not configured")

    response = requests.post(
        f"{get_ollama_base_url()}/api/chat",
        json={
            "model": model,
            "stream": False,
            "format": "json",
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        },
        timeout=60,
    )
    response.raise_for_status()
    content = response.json()["message"]["content"]
    return json.loads(content)


def chat_text(*, system_prompt: str, user_prompt: str) -> str:
    model = get_ollama_model()
    if not model:
        raise RuntimeError("OLLAMA_MODEL is not configured")

    response = requests.post(
        f"{get_ollama_base_url()}/api/chat",
        json={
            "model": model,
            "stream": False,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        },
        timeout=60,
    )
    response.raise_for_status()
    return response.json()["message"]["content"].strip()
