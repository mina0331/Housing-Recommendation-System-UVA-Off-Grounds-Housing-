from __future__ import annotations

import pandas as pd

from recommendation.features import (
    average_scores,
    average_reference_similarity,
    clip_score,
    combine_weighted_scores,
    effective_total_monthly_cost,
    load_listing_features,
    score_higher_is_better,
    score_lower_is_better,
    weighted_boolean_score,
)
from recommendation.preference import (
    HardConstraints,
    RecommendationRequest,
    SoftPreferences,
)


COMPONENT_COLUMN_MAP = {
    "cost": "cost_score",
    "distance": "distance_score",
    "availability": "availability_score",
    "amenities": "amenities_score",
    "pets": "pets_score",
    "utilities": "utilities_score",
    "move_in": "move_in_score",
    "value": "value_score",
}


def apply_hard_constraints(
    df: pd.DataFrame,
    hard: HardConstraints,
) -> pd.DataFrame:
    filtered = df.copy()
    monthly_cost = effective_total_monthly_cost(filtered)
    mask = pd.Series(True, index=filtered.index, dtype=bool)

    if hard.min_bedrooms is not None:
        mask &= filtered["bedrooms"].fillna(-1) >= hard.min_bedrooms

    if hard.party_size is not None:
        mask &= filtered["max_occupants"].fillna(-1) >= hard.party_size

    if hard.max_total_monthly_cost is not None:
        mask &= monthly_cost.fillna(float("inf")) <= hard.max_total_monthly_cost

    if hard.max_move_in_cost is not None:
        mask &= filtered["move_in_cost"].fillna(float("inf")) <= hard.max_move_in_cost

    if hard.max_distance is not None:
        mask &= filtered["distance"].fillna(float("inf")) <= hard.max_distance

    if hard.available_by is not None:
        available_dates = pd.to_datetime(filtered["availability_date"], errors="coerce").dt.date
        mask &= (
            filtered["is_available_now"]
            | (available_dates.notna() & (available_dates <= hard.available_by))
        )

    if hard.require_parking:
        mask &= filtered["has_parking"]

    if hard.require_free_parking:
        mask &= filtered["has_free_parking"]

    if hard.require_garage_parking:
        mask &= filtered["has_garage_parking"]

    if hard.require_street_parking:
        mask &= filtered["has_street_parking"]

    if hard.require_reserved_parking:
        mask &= filtered["has_reserved_parking"]

    if hard.require_covered_parking:
        mask &= filtered["has_covered_parking"]

    if hard.require_surface_lot_parking:
        mask &= filtered["has_surface_lot_parking"]

    if hard.require_laundry:
        mask &= filtered["has_any_laundry"]

    if hard.require_furnished:
        mask &= filtered["has_furnished"]

    if hard.require_pets_allowed:
        mask &= (
            filtered["pets_allowed"]
            | filtered["cats_allowed"]
            | filtered["dogs_allowed"]
        )

    if hard.require_cats_allowed:
        mask &= filtered["cats_allowed"]

    if hard.require_dogs_allowed:
        mask &= filtered["dogs_allowed"]

    if hard.exclude_contact_only:
        mask &= ~filtered["availability_requires_contact"]

    if hard.exclude_unavailable:
        mask &= ~filtered["availability_not_available"]

    filtered = filtered.loc[mask].copy()
    filtered["effective_total_monthly_cost"] = monthly_cost.loc[mask]
    return filtered


def compute_component_scores(df: pd.DataFrame, soft: SoftPreferences) -> pd.DataFrame:
    if df.empty:
        return df.copy()

    monthly_cost = df["effective_total_monthly_cost"] if "effective_total_monthly_cost" in df else effective_total_monthly_cost(df)

    cost_score = score_lower_is_better(monthly_cost, soft.budget_target)
    distance_score = score_lower_is_better(df["distance"], soft.distance_target)
    move_in_score = score_lower_is_better(df["move_in_cost"], soft.move_in_budget_target)

    availability_base = score_lower_is_better(
        df["days_until_available"],
        float(soft.desired_days_until_available) if soft.desired_days_until_available is not None else None,
    )
    availability_score = availability_base.copy()
    availability_score[df["is_available_now"]] = 1.0
    availability_score -= df["availability_requires_contact"].astype(float) * 0.20
    availability_score -= df["availability_not_available"].astype(float) * 0.40
    availability_score = availability_score.clip(lower=0.0, upper=1.0)

    amenity_score = weighted_boolean_score(df, soft.amenities.as_feature_weights())

    pet_score = average_scores(
        score_higher_is_better(df["pet_friendliness_score"]),
        weighted_boolean_score(
            df,
            {
                "pets_allowed": 1.0,
                "cats_allowed": 0.5,
                "dogs_allowed": 0.5,
            },
        ),
    )

    utility_score = average_scores(
        score_higher_is_better(df["utility_convenience_score"]),
        weighted_boolean_score(
            df,
            {
                "internet_included": 1.0,
                "trash_included": 1.0,
                "water_included": 0.5,
            },
        ),
    )

    value_score = average_scores(
        score_lower_is_better(df["price_per_bedroom"]),
        score_lower_is_better(df["price_per_sqft"]),
        score_higher_is_better(df["sqft_per_occupant"]),
    )

    component_scores = pd.DataFrame(
        {
            "cost_score": cost_score,
            "distance_score": distance_score,
            "availability_score": availability_score,
            "amenities_score": amenity_score,
            "pets_score": pet_score,
            "utilities_score": utility_score,
            "move_in_score": move_in_score,
            "value_score": value_score,
        },
        index=df.index,
    )
    return component_scores


def build_match_reasons(row: pd.Series) -> str:
    reasons: list[str] = []

    if bool(row.get("is_available_now")):
        reasons.append("available now")
    elif pd.notna(row.get("days_until_available")):
        reasons.append(f"available in {int(row['days_until_available'])} days")

    if bool(row.get("has_free_parking")):
        reasons.append("free parking")
    elif bool(row.get("has_parking")):
        reasons.append("parking")
    if bool(row.get("has_any_laundry")):
        reasons.append("laundry")
    if bool(row.get("has_gym")):
        reasons.append("gym")
    if bool(row.get("has_furnished")):
        reasons.append("furnished")
    if bool(row.get("pets_allowed")) or bool(row.get("cats_allowed")) or bool(row.get("dogs_allowed")):
        reasons.append("pet friendly")
    if pd.notna(row.get("effective_total_monthly_cost")):
        reasons.append(f"monthly ${row['effective_total_monthly_cost']:.0f}")

    return ", ".join(reasons[:4])


def normalize_feedback(feedback: dict | None) -> dict[str, list[int]]:
    feedback = feedback or {}
    normalized: dict[str, list[int]] = {}
    for reaction in ("love", "like", "hate"):
        values = feedback.get(reaction) or []
        listing_ids: list[int] = []
        for value in values:
            try:
                listing_ids.append(int(value))
            except (TypeError, ValueError):
                continue
        normalized[reaction] = sorted(set(listing_ids))
    return normalized


def _rows_for_listing_ids(df: pd.DataFrame, listing_ids: list[int]) -> pd.DataFrame:
    if not listing_ids or "listing_id" not in df.columns:
        return df.iloc[0:0].copy()
    return df.loc[df["listing_id"].isin(listing_ids)].copy()


def adjust_weights_from_feedback(
    base_weights: dict[str, float],
    ranked: pd.DataFrame,
    feedback: dict[str, list[int]],
) -> dict[str, float]:
    adjusted = {name: float(value) for name, value in base_weights.items()}
    reaction_strength = {
        "love": 0.22,
        "like": 0.10,
        "hate": -0.28,
    }

    for reaction, strength in reaction_strength.items():
        rows = _rows_for_listing_ids(ranked, feedback.get(reaction, []))
        if rows.empty:
            continue

        for component, score_column in COMPONENT_COLUMN_MAP.items():
            centered = float(rows[score_column].mean()) - 0.5
            adjusted[component] = adjusted.get(component, 0.0) + (centered * strength)

    adjusted = {name: max(value, 0.01) for name, value in adjusted.items()}
    total = sum(adjusted.values())
    if total == 0:
        equal_weight = 1.0 / len(adjusted)
        return {name: equal_weight for name in adjusted}
    return {name: value / total for name, value in adjusted.items()}


def apply_feedback_scores(
    ranked: pd.DataFrame,
    feedback: dict[str, list[int]],
) -> pd.DataFrame:
    enriched = ranked.copy()

    loved_rows = _rows_for_listing_ids(enriched, feedback.get("love", []))
    liked_rows = _rows_for_listing_ids(enriched, feedback.get("like", []))
    hated_rows = _rows_for_listing_ids(enriched, feedback.get("hate", []))

    love_similarity = average_reference_similarity(enriched, loved_rows)
    like_similarity = average_reference_similarity(enriched, liked_rows)
    hate_similarity = average_reference_similarity(enriched, hated_rows)

    feedback_adjustment = (
        (love_similarity * 0.22)
        + (like_similarity * 0.12)
        - (hate_similarity * 0.30)
    )

    enriched["love_similarity"] = love_similarity
    enriched["like_similarity"] = like_similarity
    enriched["hate_similarity"] = hate_similarity
    enriched["feedback_adjustment"] = feedback_adjustment
    enriched["final_score"] = clip_score(enriched["final_score"] + feedback_adjustment)

    if feedback.get("hate"):
        enriched = enriched.loc[~enriched["listing_id"].isin(feedback["hate"])].copy()

    return enriched


def build_feedback_note(row: pd.Series, feedback: dict[str, list[int]]) -> str | None:
    listing_id = row.get("listing_id")

    if listing_id in feedback.get("love", []):
        return "You loved this one."
    if listing_id in feedback.get("like", []):
        return "You liked this one."
    if float(row.get("love_similarity", 0.0)) >= 0.75:
        return "Similar to a place you loved."
    if float(row.get("like_similarity", 0.0)) >= 0.75:
        return "Close to a place you liked."
    return None


def rank_listings(
    request: RecommendationRequest | None = None,
    *,
    df: pd.DataFrame | None = None,
    engine=None,
    feedback: dict | None = None,
) -> pd.DataFrame:
    request = request or RecommendationRequest()
    source = load_listing_features(hard=request.hard, engine=engine) if df is None else df.copy()
    feedback = normalize_feedback(feedback)

    filtered = source if df is None else apply_hard_constraints(source, request.hard)
    if filtered.empty:
        return filtered

    if "effective_total_monthly_cost" not in filtered.columns:
        filtered = filtered.copy()
        filtered["effective_total_monthly_cost"] = effective_total_monthly_cost(filtered)

    component_scores = compute_component_scores(filtered, request.soft)
    weight_map = request.soft.weights.normalized()

    final_score = combine_weighted_scores(
        {
            "cost": component_scores["cost_score"],
            "distance": component_scores["distance_score"],
            "availability": component_scores["availability_score"],
            "amenities": component_scores["amenities_score"],
            "pets": component_scores["pets_score"],
            "utilities": component_scores["utilities_score"],
            "move_in": component_scores["move_in_score"],
            "value": component_scores["value_score"],
        },
        weight_map,
    )

    ranked = filtered.join(component_scores)
    ranked["final_score"] = final_score
    ranked["match_reasons"] = ranked.apply(build_match_reasons, axis=1)

    if any(feedback.values()):
        adjusted_weights = adjust_weights_from_feedback(weight_map, ranked, feedback)
        ranked["final_score"] = combine_weighted_scores(
            {
                component: ranked[column]
                for component, column in COMPONENT_COLUMN_MAP.items()
            },
            adjusted_weights,
        )
        ranked = apply_feedback_scores(ranked, feedback)
    else:
        ranked["love_similarity"] = 0.0
        ranked["like_similarity"] = 0.0
        ranked["hate_similarity"] = 0.0
        ranked["feedback_adjustment"] = 0.0

    ranked["feedback_note"] = ranked.apply(build_feedback_note, axis=1, feedback=feedback)
    ranked = ranked.sort_values(
        by=["final_score", "effective_total_monthly_cost", "distance"],
        ascending=[False, True, True],
    )
    return ranked.head(request.limit).reset_index(drop=True)


def recommend_from_dict(
    payload: dict,
    *,
    df: pd.DataFrame | None = None,
    engine=None,
    feedback: dict | None = None,
) -> pd.DataFrame:
    request = RecommendationRequest.from_dict(payload)
    return rank_listings(request, df=df, engine=engine, feedback=feedback)


def example_request() -> RecommendationRequest:
    return RecommendationRequest(
        hard=HardConstraints(
            min_bedrooms=2,
            party_size=2,
            max_total_monthly_cost=2200,
            max_distance=3.0,
        ),
        soft=SoftPreferences.from_dict(
            {
                "budget_target": 2000,
                "distance_target": 1.5,
                "desired_days_until_available": 30,
                "amenities": {
                    "parking": 1.0,
                    "laundry": 1.0,
                    "gym": 0.5,
                    "furnished": 0.25,
                },
            }
        ),
        limit=10,
    )
