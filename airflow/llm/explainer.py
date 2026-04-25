from __future__ import annotations

import logging
import os

from openai import OpenAI


logger = logging.getLogger(__name__)


def _get_client() -> OpenAI | None:
    if not os.getenv("OPENAI_API_KEY"):
        return None
    return OpenAI()


def _fallback_explanation(listings: list[dict]) -> str:
    if not listings:
        return "I couldn't find any matching listings yet."

    lines = []
    for listing in listings[:5]:
        name = listing.get("property_name") or "Listing"
        reasons = listing.get("match_reasons") or "It aligns with several of your preferences."
        lines.append(f"- {name}: {reasons}")
    return "\n".join(lines)


def _summarize_listing_for_explainer(listing: dict) -> dict:
    return {
        "property_name": listing.get("property_name"),
        "address": listing.get("address"),
        "match_reasons": listing.get("match_reasons"),
        "availability": listing.get("availability_display"),
        "monthly_price": listing.get("price"),
        "estimated_total_monthly_cost": listing.get("total_monthly_cost"),
        "move_in_cost": listing.get("move_in_cost"),
        "distance": listing.get("distance"),
        "bedrooms": listing.get("bedrooms"),
        "bathrooms": listing.get("bathrooms"),
        "parking": listing.get("has_parking"),
        "laundry": listing.get("has_any_laundry"),
        "gym": listing.get("has_gym"),
        "furnished": listing.get("has_furnished"),
        "pets_allowed": listing.get("pets_allowed"),
        "feedback_note": listing.get("feedback_note"),
    }


def explain_results_with_llm(prefs, listings) -> str:
    client = _get_client()
    if client is None:
        logger.info("LLM explainer using plain fallback because OPENAI_API_KEY is not set")
        return _fallback_explanation(listings)

    try:
        listing_summaries = [_summarize_listing_for_explainer(listing) for listing in listings[:5]]
        response = client.responses.create(
            model="gpt-4.1-mini",
            input=f"""
        You are a housing recommendation assistant for UVA students.
        Explain the strongest matches clearly and concisely.

        User preferences:
        {prefs.model_dump()}

        Top listings:
        {listing_summaries}

        Instructions:
        - Explain why each listing is a good match
        - Reference specific features like price, distance, amenities, and availability
        - Use the match_reasons field when present
        - Highlight trade-offs briefly when useful
        - Do not invent details
        - Keep the answer concise
        - Never mention internal field names, raw JSON keys, Python names, or database column names
        - Use natural phrases like "total monthly cost" instead of any internal variable name

        Format:
        - 1 to 2 short bullet points per listing
        """,
        )
        return response.output_text
    except Exception as exc:
        logger.warning("LLM explainer falling back after OpenAI failure: %s", exc)
        return _fallback_explanation(listings)
