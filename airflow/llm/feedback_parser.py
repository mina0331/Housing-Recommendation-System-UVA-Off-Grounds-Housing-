from __future__ import annotations

import os
import re

from openai import OpenAI

from .feedback_schema import ListingFeedback
from .ollama_client import chat_json, ollama_available


def _get_client() -> OpenAI | None:
    if not os.getenv("OPENAI_API_KEY"):
        return None
    return OpenAI()


def _heuristic_parse_feedback(user_message: str) -> ListingFeedback:
    text = user_message.lower()
    liked_listing_ids = [int(match) for match in re.findall(r"(?:like|love|liked|loved)\s+(?:listing\s+)?#?(\d+)", text)]
    disliked_listing_ids = [int(match) for match in re.findall(r"(?:hate|dislike|disliked|remove)\s+(?:listing\s+)?#?(\d+)", text)]

    return ListingFeedback(
        cheaper=any(token in text for token in ["cheaper", "less expensive", "lower budget"]),
        closer=any(token in text for token in ["closer", "nearer", "less far"]),
        more_amenities="more amenities" in text,
        more_available=any(token in text for token in ["available sooner", "more available", "available now"]),
        more_pet_friendly="more pet friendly" in text,
        liked_listing_ids=liked_listing_ids,
        disliked_listing_ids=disliked_listing_ids,
    )


def parse_feedback_with_llm(user_message: str) -> ListingFeedback:
    client = _get_client()
    if client is None and ollama_available():
        try:
            payload = chat_json(
                system_prompt="""
                Extract feedback about recommended housing listings.
                Return only valid JSON matching this schema:
                {
                  "cheaper": bool,
                  "closer": bool,
                  "more_amenities": bool,
                  "more_available": bool,
                  "more_pet_friendly": bool,
                  "liked_listing_ids": int[],
                  "disliked_listing_ids": int[]
                }
                Only mark feedback that is clearly stated.
                Do not guess listing IDs unless the user explicitly refers to a listing number.
                """,
                user_prompt=user_message,
            )
            return ListingFeedback(**payload)
        except Exception:
            return _heuristic_parse_feedback(user_message)

    if client is None:
        return _heuristic_parse_feedback(user_message)

    try:
        response = client.responses.parse(
            model="gpt-4.1-mini",
            input=[
                {
                    "role": "system",
                    "content": """
                    Extract feedback about the recommended housing listings.
                    Only mark feedback that is clearly stated.
                    Do not guess listing IDs unless the user explicitly refers to a listing number.
                    """,
                },
                {
                    "role": "user",
                    "content": user_message,
                },
            ],
            text_format=ListingFeedback,
        )
        return response.output_parsed
    except Exception:
        return _heuristic_parse_feedback(user_message)
