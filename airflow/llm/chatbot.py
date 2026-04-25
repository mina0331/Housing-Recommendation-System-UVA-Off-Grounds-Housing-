from __future__ import annotations

from recommendation.preference import RecommendationRequest
from recommendation.ranker import rank_listings

from .explainer import explain_results_with_llm
from .feedback_parser import parse_feedback_with_llm
from .feedback_schema import ListingFeedback
from .followups import get_followup_question
from .parser import parse_preferences_with_llm
from .schemas import LLMHousingPreferences
from .state import ChatState, merge_feedback, merge_preferences


def _compact_results_for_state(listings: list[dict]) -> list[dict]:
    compact: list[dict] = []
    for index, listing in enumerate(listings, start=1):
        compact.append(
            {
                "position": index,
                "listing_id": listing.get("listing_id"),
                "property_name": listing.get("property_name"),
                "address": listing.get("address"),
            }
        )
    return compact


def _apply_feedback_hints_to_preferences(
    prefs: LLMHousingPreferences,
    feedback: ListingFeedback,
) -> LLMHousingPreferences:
    updates = prefs.model_copy(deep=True)

    if feedback.cheaper and updates.target_budget is not None:
        updates.target_budget = max(updates.target_budget * 0.9, 0)

    if feedback.closer and updates.max_distance is not None:
        updates.max_distance = max(updates.max_distance * 0.8, 0.1)

    if feedback.more_pet_friendly:
        updates.require_pets_allowed = True

    return updates


def llm_prefs_to_recommendation_request(prefs: LLMHousingPreferences) -> RecommendationRequest:
    payload = {
        "hard": {
            "max_budget": prefs.max_budget,
            "min_bedrooms": prefs.min_bedrooms,
            "party_size": prefs.party_size,
            "max_distance": prefs.max_distance,
            "available_by": prefs.available_by,
            "require_parking": prefs.require_parking,
            "require_laundry": prefs.require_laundry,
            "require_furnished": prefs.require_furnished,
            "require_pets_allowed": prefs.require_pets_allowed,
            "require_cats_allowed": prefs.require_cats_allowed,
            "require_dogs_allowed": prefs.require_dogs_allowed,
            "max_move_in_cost": prefs.move_in_budget,
        },
        "soft": {
            "budget_target": prefs.target_budget or prefs.max_budget,
            "distance_target": prefs.max_distance,
            "move_in_budget_target": prefs.move_in_budget,
            "desired_days_until_available": prefs.desired_days_until_available,
        },
        "limit": prefs.limit,
    }
    return RecommendationRequest.from_dict(payload)


def handle_chat_message(user_message: str, state: ChatState, engine):
    state.turn_count += 1

    new_prefs = parse_preferences_with_llm(user_message)
    state.preferences = merge_preferences(state.preferences, new_prefs)

    if state.last_results:
        new_feedback = parse_feedback_with_llm(user_message, last_results=state.last_results)
        state.feedback = merge_feedback(state.feedback, new_feedback)
        state.preferences = _apply_feedback_hints_to_preferences(state.preferences, new_feedback)

    followup = get_followup_question(state.preferences)
    if followup:
        return {
            "type": "followup",
            "state": state.model_dump(),
            "message": followup,
        }

    request = llm_prefs_to_recommendation_request(state.preferences)
    ranked = rank_listings(
        request=request,
        engine=engine,
        feedback=state.feedback.to_ranker_feedback(),
    )

    listings = ranked.to_dict(orient="records")
    state.last_results = _compact_results_for_state(listings)

    explanation = explain_results_with_llm(
        state.preferences,
        listings,
    )

    return {
        "type": "recommendation",
        "state": state.model_dump(),
        "listings": listings,
        "message": explanation,
    }
