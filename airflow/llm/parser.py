from __future__ import annotations

from datetime import datetime
import logging
import os
import re

from openai import OpenAI

from .schemas import LLMHousingPreferences


logger = logging.getLogger(__name__)


def _get_client() -> OpenAI | None:
    if not os.getenv("OPENAI_API_KEY"):
        return None
    return OpenAI()


def _parse_money(text_value: str) -> float:
    return float(text_value.replace(",", ""))


def _search_money(patterns: list[str], text: str) -> float | None:
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            return _parse_money(match.group(1))
    return None


def _search_date(text: str) -> datetime.date | None:
    month_name_match = re.search(
        r"\b(?:move in by|by|available by|before)\s+"
        r"(january|february|march|april|may|june|july|august|september|october|november|december)\s+"
        r"(\d{1,2})(?:,)?\s+(\d{4})\b",
        text,
        re.I,
    )
    if month_name_match:
        month_name, day, year = month_name_match.groups()
        return datetime.strptime(f"{month_name} {day} {year}", "%B %d %Y").date()

    numeric_match = re.search(
        r"\b(?:move in by|by|available by|before)\s+(\d{1,2}/\d{1,2}/\d{2,4})\b",
        text,
        re.I,
    )
    if numeric_match:
        raw = numeric_match.group(1)
        for fmt in ("%m/%d/%Y", "%m/%d/%y"):
            try:
                return datetime.strptime(raw, fmt).date()
            except ValueError:
                continue

    return None


def _has_local_requirement(text: str, keyword: str) -> bool:
    clauses = [clause.strip() for clause in re.split(r"[.!?;,]", text) if clause.strip()]
    for clause in clauses:
        if keyword not in clause:
            continue
        if any(token in clause for token in ["preferred", "prefer", "nice to have", "would be nice"]):
            return False
        if any(token in clause for token in ["must", "must-have", "must have", "required", "requirement", "need", "needs"]):
            return True
    return False


def _heuristic_parse_preferences(user_message: str) -> LLMHousingPreferences:
    text = user_message.lower()
    parsed: dict = {}
    compact_text = text.strip()

    monthly_budget = _search_money(
        [
            r"\b(?:under|up to|max(?:imum)?|budget(?: is)?|monthly budget(?: is)?|rent(?: is)?|monthly rent(?: is)?)\s*\$?\s*(\d[\d,]*)\b",
            r"\$\s*(\d[\d,]*)\s*(?:/month|per month|monthly)\b",
            r"^\$?\s*(\d[\d,]*)\s*$",
        ],
        text,
    )
    if monthly_budget is not None:
        parsed["max_budget"] = monthly_budget
        parsed["target_budget"] = parsed["max_budget"]

    move_in_budget = _search_money(
        [
            r"\b(?:move[- ]in costs?|move[- ]in budget|upfront costs?|upfront budget|deposit budget)\s*(?:under|up to|below|around|is)?\s*\$?\s*(\d[\d,]*)\b",
            r"\bkeep move[- ]in costs?\s*(?:under|below)\s*\$?\s*(\d[\d,]*)\b",
        ],
        text,
    )
    if move_in_budget is not None:
        parsed["move_in_budget"] = move_in_budget

    distance_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:miles|mile|mi)\b", text)
    if distance_match and (
        any(token in text for token in ["distance", "grounds", "uva", "campus", "walk"])
        or re.fullmatch(r"\d+(?:\.\d+)?\s*(?:miles|mile|mi)", compact_text) is not None
    ):
        parsed["max_distance"] = float(distance_match.group(1))

    bedroom_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:bed|beds|bedroom|bedrooms|br)\b", text)
    if bedroom_match:
        parsed["min_bedrooms"] = float(bedroom_match.group(1))

    party_match = re.search(r"(\d+)\s*(?:people|persons|person|roommates?)\b", text)
    if party_match:
        parsed["party_size"] = int(party_match.group(1))

    limit_match = re.search(r"\b(?:show|give|recommend|top)\s+(?:me\s+)?(\d+)\b", text)
    if limit_match:
        parsed["limit"] = max(int(limit_match.group(1)), 1)

    available_by = _search_date(text)
    if available_by is not None:
        parsed["available_by"] = available_by

    parsed["require_parking"] = _has_local_requirement(text, "parking")
    parsed["require_laundry"] = _has_local_requirement(text, "laundry")
    parsed["require_furnished"] = _has_local_requirement(text, "furnished")
    parsed["require_pets_allowed"] = _has_local_requirement(text, "pet friendly") or _has_local_requirement(text, "pets allowed")
    parsed["require_cats_allowed"] = _has_local_requirement(text, "cats")
    parsed["require_dogs_allowed"] = _has_local_requirement(text, "dogs")

    return LLMHousingPreferences(**parsed)


def parse_preferences_with_llm(user_message: str) -> LLMHousingPreferences:
    client = _get_client()
    if client is None:
        logger.info("LLM parser using heuristic fallback because OPENAI_API_KEY is not set")
        return _heuristic_parse_preferences(user_message)

    try:
        response = client.responses.parse(
            model="gpt-4.1-mini",
            input=[
                {
                    "role": "system",
                    "content": """
                    You extract structured preferences for a UVA off-campus housing recommender.
                    The app only recommends off-campus rentals near UVA.
                    Assume off-campus housing by default unless the user explicitly says otherwise.

                    Extract only these supported fields:
                    - max_budget: maximum total monthly rent the user will accept
                    - target_budget: ideal monthly budget when stated or implied
                    - min_bedrooms: minimum bedrooms needed
                    - party_size: number of people who need to fit
                    - max_distance: farthest acceptable distance from Grounds/UVA/campus in miles
                    - move_in_budget: maximum acceptable upfront or move-in cost
                    - available_by: latest acceptable move-in date
                    - desired_days_until_available: preferred availability timing when the user talks in relative time
                    - require_parking
                    - require_laundry
                    - require_furnished
                    - require_pets_allowed
                    - require_cats_allowed
                    - require_dogs_allowed
                    - vibe: style words like quiet, social, luxury, student-friendly when explicitly stated
                    - limit: number of listings requested

                    Extraction rules:
                    - Only populate fields that are clearly stated or strongly implied.
                    - Treat words like "must", "need", "required", and "dealbreaker" as hard requirements.
                    - Treat words like "preferred", "nice to have", and "would be nice" as soft preferences, not hard requirements.
                    - Do not invent unsupported fields.
                    - Do not ask questions in your output.
                    - Return structured data only.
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
    except Exception as exc:
        logger.warning("LLM parser falling back to heuristics after OpenAI parse failure: %s", exc)
        return _heuristic_parse_preferences(user_message)
