from __future__ import annotations

import logging
import os

from openai import OpenAI

from .schemas import LLMHousingPreferences


logger = logging.getLogger(__name__)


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
        logger.info("LLM follow-up generator using fixed fallback because OPENAI_API_KEY is not set")
        return fallback

    try:
        response = client.responses.create(
            model="gpt-4.1-mini",
            input=f"""
You are a helpful UVA off-campus housing recommendation assistant.
The app only recommends off-campus rentals near UVA.
Always assume the user wants off-campus rentals unless they explicitly say otherwise.
Never ask whether they want on-campus housing, off-campus housing, or both.

The recommender works best when it knows these fields:
- max_budget: maximum monthly rent
- max_distance: farthest acceptable distance from Grounds in miles
- min_bedrooms
- party_size
- move_in_budget
- available_by
- require_parking
- require_laundry
- require_furnished
- require_pets_allowed / require_cats_allowed / require_dogs_allowed
- limit

Your job is only to ask for the single most important missing field that would unblock ranking.
Prefer these priorities for follow-ups:
1. max_budget
2. max_distance
3. min_bedrooms or party_size
4. move_in date or move-in budget only if the user has already mentioned timing or upfront cost sensitivity

Question rules:
- Ask exactly one question.
- Keep it to one short sentence.
- Do not ask about features already present in the extracted preferences.
- Do not ask about unsupported concepts.
- Do not ask broad scope questions like housing type, on-campus vs off-campus, or whether they want rentals in general.
- Use natural language, but anchor the question to one of the supported fields above.

Current extracted preferences:
{preferences.model_dump()}

Ask exactly one short follow-up question that would best unblock the housing search.
""",
        )
        question = (response.output_text or "").strip()
        return question or fallback
    except Exception as exc:
        logger.warning("LLM follow-up generator falling back after OpenAI failure: %s", exc)
        return fallback
