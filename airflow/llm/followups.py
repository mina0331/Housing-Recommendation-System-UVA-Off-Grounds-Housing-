from __future__ import annotations

from .schemas import LLMHousingPreferences


def get_missing_info_question(prefs: LLMHousingPreferences) -> str | None:
    if prefs.max_budget is None:
        return "What is your maximum monthly rent?"

    if prefs.max_distance is None:
        return "How far from Grounds are you willing to live?"

    if prefs.min_bedrooms is None and prefs.party_size is None:
        return "How many bedrooms or roommates do you need?"

    return None


def get_followup_question(preferences: LLMHousingPreferences) -> str | None:
    return get_missing_info_question(preferences)
