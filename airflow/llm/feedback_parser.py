from __future__ import annotations

import logging
import os
import re

from openai import OpenAI

from .feedback_schema import ListingFeedback


logger = logging.getLogger(__name__)


def _get_client() -> OpenAI | None:
    if not os.getenv("OPENAI_API_KEY"):
        return None
    return OpenAI()


ORDINAL_WORDS = {
    "first": 0,
    "1st": 0,
    "second": 1,
    "2nd": 1,
    "third": 2,
    "3rd": 2,
    "fourth": 3,
    "4th": 3,
    "fifth": 4,
    "5th": 4,
    "last": -1,
}


def _listing_id_for_position(last_results: list[dict], position: int) -> int | None:
    if not last_results:
        return None
    try:
        listing = last_results[position]
    except IndexError:
        return None
    listing_id = listing.get("listing_id")
    try:
        return int(listing_id)
    except (TypeError, ValueError):
        return None


def _listing_ids_from_context(text: str, last_results: list[dict]) -> tuple[list[int], list[int]]:
    liked_ids: list[int] = []
    disliked_ids: list[int] = []

    like_pattern = re.compile(r"(?:like|love|liked|loved)\s+(?:the\s+)?(first|1st|second|2nd|third|3rd|fourth|4th|fifth|5th|last)\b")
    dislike_pattern = re.compile(r"(?:hate|dislike|disliked|remove|skip)\s+(?:the\s+)?(first|1st|second|2nd|third|3rd|fourth|4th|fifth|5th|last)\b")

    for match in like_pattern.findall(text):
        listing_id = _listing_id_for_position(last_results, ORDINAL_WORDS[match])
        if listing_id is not None:
            liked_ids.append(listing_id)

    for match in dislike_pattern.findall(text):
        listing_id = _listing_id_for_position(last_results, ORDINAL_WORDS[match])
        if listing_id is not None:
            disliked_ids.append(listing_id)

    for listing in last_results:
        property_name = (listing.get("property_name") or "").strip().lower()
        if not property_name or property_name not in text:
            continue
        listing_id = listing.get("listing_id")
        try:
            listing_id = int(listing_id)
        except (TypeError, ValueError):
            continue
        if re.search(rf"(?:like|love|liked|loved).*{re.escape(property_name)}|{re.escape(property_name)}.*(?:like|love|liked|loved)", text):
            liked_ids.append(listing_id)
        if re.search(rf"(?:hate|dislike|disliked|remove|skip).*{re.escape(property_name)}|{re.escape(property_name)}.*(?:hate|dislike|disliked|remove|skip)", text):
            disliked_ids.append(listing_id)

    return sorted(set(liked_ids)), sorted(set(disliked_ids))


def _heuristic_parse_feedback(user_message: str, last_results: list[dict] | None = None) -> ListingFeedback:
    text = user_message.lower()
    liked_listing_ids = [int(match) for match in re.findall(r"(?:like|love|liked|loved)\s+(?:listing\s+)?#?(\d+)", text)]
    disliked_listing_ids = [int(match) for match in re.findall(r"(?:hate|dislike|disliked|remove)\s+(?:listing\s+)?#?(\d+)", text)]
    contextual_likes, contextual_dislikes = _listing_ids_from_context(text, last_results or [])

    return ListingFeedback(
        cheaper=any(token in text for token in ["cheaper", "less expensive", "lower budget"]),
        closer=any(token in text for token in ["closer", "nearer", "less far"]),
        more_amenities="more amenities" in text,
        more_available=any(token in text for token in ["available sooner", "more available", "available now"]),
        more_pet_friendly="more pet friendly" in text,
        liked_listing_ids=sorted(set(liked_listing_ids + contextual_likes)),
        disliked_listing_ids=sorted(set(disliked_listing_ids + contextual_dislikes)),
    )


def parse_feedback_with_llm(user_message: str, last_results: list[dict] | None = None) -> ListingFeedback:
    client = _get_client()
    if client is None:
        logger.info("LLM feedback parser using heuristic fallback because OPENAI_API_KEY is not set")
        return _heuristic_parse_feedback(user_message, last_results=last_results)

    try:
        response = client.responses.parse(
            model="gpt-4.1-mini",
            input=[
                {
                    "role": "system",
                    "content": """
                    Extract feedback about the recommended housing listings.
                    Only mark feedback that is clearly stated.
                    You may resolve references like "the first one" or a named property
                    only when they clearly match the provided recent results.
                    """,
                },
                {
                    "role": "user",
                    "content": f"Recent results: {last_results or []}\n\nUser message: {user_message}",
                },
            ],
            text_format=ListingFeedback,
        )
        return response.output_parsed
    except Exception as exc:
        logger.warning("LLM feedback parser falling back to heuristics after OpenAI parse failure: %s", exc)
        return _heuristic_parse_feedback(user_message, last_results=last_results)
