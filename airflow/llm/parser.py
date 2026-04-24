from __future__ import annotations

import os
import re

from openai import OpenAI

from .ollama_client import chat_json, ollama_available
from .schemas import LLMHousingPreferences


def _get_client() -> OpenAI | None:
    if not os.getenv("OPENAI_API_KEY"):
        return None
    return OpenAI()


def _heuristic_parse_preferences(user_message: str) -> LLMHousingPreferences:
    text = user_message.lower()
    parsed: dict = {}

    budget_match = re.search(r"\$?\s*(\d[\d,]*)\s*(?:/month|per month|monthly)?", text)
    if budget_match and any(token in text for token in ["budget", "max", "under", "up to", "monthly", "rent"]):
        parsed["max_budget"] = float(budget_match.group(1).replace(",", ""))
        parsed["target_budget"] = parsed["max_budget"]

    distance_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:miles|mile|mi)\b", text)
    if distance_match and any(token in text for token in ["distance", "grounds", "uva", "campus", "walk"]):
        parsed["max_distance"] = float(distance_match.group(1))

    bedroom_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:bed|beds|bedroom|bedrooms|br)\b", text)
    if bedroom_match:
        parsed["min_bedrooms"] = float(bedroom_match.group(1))

    party_match = re.search(r"(\d+)\s*(?:people|persons|person|roommates?)\b", text)
    if party_match:
        parsed["party_size"] = int(party_match.group(1))

    limit_match = re.search(r"\b(?:show|give|recommend|top)\s+(\d+)\b", text)
    if limit_match:
        parsed["limit"] = max(int(limit_match.group(1)), 1)

    parsed["require_parking"] = "parking" in text and any(token in text for token in ["must", "need", "require"])
    parsed["require_laundry"] = "laundry" in text and any(token in text for token in ["must", "need", "require"])
    parsed["require_furnished"] = "furnished" in text and any(token in text for token in ["must", "need", "require"])
    parsed["require_pets_allowed"] = any(token in text for token in ["pet friendly", "pets allowed"]) and any(
        token in text for token in ["must", "need", "require"]
    )
    parsed["require_cats_allowed"] = "cats" in text and any(token in text for token in ["must", "need", "require"])
    parsed["require_dogs_allowed"] = "dogs" in text and any(token in text for token in ["must", "need", "require"])

    return LLMHousingPreferences(**parsed)


def parse_preferences_with_llm(user_message: str) -> LLMHousingPreferences:
    client = _get_client()
    if client is None and ollama_available():
        try:
            payload = chat_json(
                system_prompt="""
                Extract housing preferences from the user's message.
                Return only valid JSON matching this schema:
                {
                  "max_budget": float|null,
                  "target_budget": float|null,
                  "min_bedrooms": float|null,
                  "party_size": int|null,
                  "max_distance": float|null,
                  "move_in_budget": float|null,
                  "desired_days_until_available": int|null,
                  "require_parking": bool,
                  "require_laundry": bool,
                  "require_furnished": bool,
                  "require_pets_allowed": bool,
                  "require_cats_allowed": bool,
                  "require_dogs_allowed": bool,
                  "vibe": string|null,
                  "limit": int
                }
                Only include preferences that are clearly stated or strongly implied.
                Do not make up missing values.
                """,
                user_prompt=user_message,
            )
            return LLMHousingPreferences(**payload)
        except Exception:
            return _heuristic_parse_preferences(user_message)

    if client is None:
        return _heuristic_parse_preferences(user_message)

    try:
        response = client.responses.parse(
            model="gpt-4.1-mini",
            input=[
                {
                    "role": "system",
                    "content": """
                    Extract housing preferences from the user's message.
                    Only include preferences that are clearly stated or strongly implied.
                    Do not make up missing values.
                    """,
                },
                {
                    "role": "user",
                    "content": user_message,
                },
            ],
            text_format=LLMHousingPreferences,
        )
        return response.output_parsed
    except Exception:
        return _heuristic_parse_preferences(user_message)
