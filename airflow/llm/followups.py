from __future__ import annotations

import os

from openai import OpenAI

from .schemas import LLMHousingPreferences


def get_missing_info_question(prefs: LLMHousingPreferences) -> str | None:
    if prefs.max_budget is None:
        return "What is your maximum monthly rent?"

    if prefs.max_distance is None:
        return "How far from Grounds are you willing to live?"

    if prefs.min_bedrooms is None and prefs.party_size is None:
        return "How many bedrooms or roommates do you need?"

    return None


def _get_client() -> OpenAI | None:
    if not os.getenv("OPENAI_API_KEY"):
        return None
    return OpenAI()


def get_followup_question(preferences: LLMHousingPreferences) -> str | None:
    fallback = get_missing_info_question(preferences)
    if fallback is None:
        return None

    client = _get_client()
    if client is None:
        return fallback

    try:
        response = client.responses.create(
            model="gpt-4.1-mini",
            input=f"""
You are a helpful UVA housing recommendation assistant.

Current extracted preferences:
{preferences.model_dump()}

Ask exactly one short follow-up question that would best unblock the housing search.
Keep it conversational, specific, and no more than one sentence.
Only ask for one missing thing.
""",
        )
        question = (response.output_text or "").strip()
        return question or fallback
    except Exception:
        return fallback
