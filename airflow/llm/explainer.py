from __future__ import annotations

import os

from openai import OpenAI

from .ollama_client import chat_text, ollama_available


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


def explain_results_with_llm(prefs, listings) -> str:
    client = _get_client()
    if client is None and ollama_available():
        try:
            return chat_text(
                system_prompt="""
                You are a housing recommendation assistant for UVA students.
                Explain the strongest matches clearly and concisely.
                Use bullet points, reference specific features when present, and do not invent details.
                """,
                user_prompt=f"""
                User preferences:
                {prefs.model_dump()}

                Top listings:
                {listings[:5]}
                """,
            )
        except Exception:
            return _fallback_explanation(listings)

    if client is None:
        return _fallback_explanation(listings)

    try:
        response = client.responses.create(
            model="gpt-4.1-mini",
            input=f"""
        You are a housing recommendation assistant for UVA students.
        Explain the strongest matches clearly and concisely.

        User preferences:
        {prefs.model_dump()}

        Top listings:
        {listings[:5]}

        Instructions:
        - Explain why each listing is a good match
        - Reference specific features like price, distance, amenities, and availability
        - Use the match_reasons field when present
        - Highlight trade-offs briefly when useful
        - Do not invent details
        - Keep the answer concise

        Format:
        - 1 to 2 short bullet points per listing
        """,
        )
        return response.output_text
    except Exception:
        return _fallback_explanation(listings)
