from __future__ import annotations

import pandas as pd
from sqlalchemy import text

from include.load.migrate_to_db import get_engine


FEATURE_TABLE = "public.listing_features"

REQUIRED_COLUMNS = {
    "listing_id",
    "property_id",
    "property_name",
    "distance",
    "price",
    "total_monthly_cost",
    "move_in_cost",
    "days_until_available",
    "is_available_now",
    "availability_requires_contact",
    "availability_not_available",
    "has_parking",
    "has_free_parking",
    "has_garage_parking",
    "has_street_parking",
    "has_reserved_parking",
    "has_covered_parking",
    "has_surface_lot_parking",
    "has_any_laundry",
    "has_gym",
    "has_furnished",
    "pet_friendliness_score",
    "utility_convenience_score",
    "price_per_bedroom",
    "price_per_sqft",
    "sqft_per_occupant",
}

NUMERIC_COLUMNS = [
    "bedrooms",
    "bathrooms",
    "distance",
    "price",
    "sqft",
    "max_occupants",
    "price_per_sqft",
    "price_per_bedroom",
    "sqft_per_occupant",
    "bedrooms_per_occupant",
    "days_until_available",
    "mandatory_monthly_fees",
    "utility_fee_monthly",
    "parking_fee_monthly",
    "pet_rent_monthly",
    "optional_addon_monthly",
    "mandatory_one_time_fees",
    "security_deposit",
    "application_fee",
    "pet_fee_one_time",
    "total_monthly_cost",
    "move_in_cost",
    "pet_friendliness_score",
    "utility_convenience_score",
]

BOOLEAN_COLUMNS = [
    "is_available_now",
    "has_availability_date",
    "availability_requires_contact",
    "availability_not_available",
    "has_pool",
    "has_gym",
    "has_laundry_in_unit",
    "has_laundry_shared",
    "has_parking",
    "has_free_parking",
    "has_garage_parking",
    "has_street_parking",
    "has_reserved_parking",
    "has_covered_parking",
    "has_surface_lot_parking",
    "has_pet_friendly",
    "has_balcony_patio_deck",
    "has_air_conditioning",
    "has_heating",
    "has_internet_wifi",
    "has_furnished",
    "has_storage",
    "has_outdoor_space",
    "has_appliances_kitchen",
    "has_flooring",
    "has_accessibility",
    "has_security_access",
    "has_workspace_business",
    "has_package_mail",
    "has_transportation",
    "has_sports_recreation",
    "has_utilities_included",
    "has_management_services",
    "has_any_laundry",
    "pets_allowed",
    "cats_allowed",
    "dogs_allowed",
    "internet_included",
    "trash_included",
    "water_included",
    "electric_usage_based",
    "has_variable_fees",
    "has_usage_based_fees",
    "missing_price",
    "missing_sqft",
    "missing_bedrooms",
    "missing_bathrooms",
    "missing_availability",
]

DATE_COLUMNS = ["availability_date", "feature_generated_at"]

SIMILARITY_NUMERIC_WEIGHTS = {
    "effective_total_monthly_cost": 1.2,
    "move_in_cost": 0.9,
    "distance": 1.1,
    "bedrooms": 0.8,
    "bathrooms": 0.6,
    "sqft": 0.7,
    "max_occupants": 0.8,
    "days_until_available": 0.8,
    "price_per_bedroom": 0.9,
    "price_per_sqft": 0.6,
    "sqft_per_occupant": 0.7,
    "pet_friendliness_score": 0.5,
    "utility_convenience_score": 0.4,
}

SIMILARITY_BOOLEAN_WEIGHTS = {
    "is_available_now": 0.5,
    "availability_requires_contact": 0.2,
    "has_parking": 0.7,
    "has_free_parking": 0.5,
    "has_garage_parking": 0.35,
    "has_street_parking": 0.2,
    "has_reserved_parking": 0.3,
    "has_covered_parking": 0.25,
    "has_surface_lot_parking": 0.2,
    "has_any_laundry": 0.8,
    "has_gym": 0.4,
    "has_furnished": 0.5,
    "has_air_conditioning": 0.4,
    "pets_allowed": 0.7,
    "cats_allowed": 0.3,
    "dogs_allowed": 0.3,
    "internet_included": 0.3,
    "trash_included": 0.2,
    "water_included": 0.2,
}


def _is_truthy_sql(column: str) -> str:
    return f"COALESCE({column}::text, '0') IN ('1', 'true', 't')"


def _is_not_truthy_sql(column: str) -> str:
    return f"COALESCE({column}::text, '0') NOT IN ('1', 'true', 't')"


def _build_listing_features_query(hard=None, columns: list[str] | None = None) -> tuple[str, dict]:
    select_clause = ", ".join(columns) if columns else "*"
    sql = f"SELECT {select_clause} FROM {FEATURE_TABLE}"
    params: dict = {}
    conditions: list[str] = []

    if hard is None:
        return sql, params

    if hard.min_bedrooms is not None:
        conditions.append("bedrooms >= :min_bedrooms")
        params["min_bedrooms"] = hard.min_bedrooms

    if hard.party_size is not None:
        conditions.append("max_occupants >= :party_size")
        params["party_size"] = hard.party_size

    if hard.max_total_monthly_cost is not None:
        conditions.append("COALESCE(total_monthly_cost, price) <= :max_total_monthly_cost")
        params["max_total_monthly_cost"] = hard.max_total_monthly_cost

    if hard.max_move_in_cost is not None:
        conditions.append("move_in_cost <= :max_move_in_cost")
        params["max_move_in_cost"] = hard.max_move_in_cost

    if hard.max_distance is not None:
        conditions.append("distance <= :max_distance")
        params["max_distance"] = hard.max_distance

    if hard.available_by is not None:
        conditions.append(
            f"({_is_truthy_sql('is_available_now')} OR (availability_date IS NOT NULL AND availability_date <= :available_by))"
        )
        params["available_by"] = hard.available_by

    if hard.require_parking:
        conditions.append(_is_truthy_sql("has_parking"))

    if hard.require_free_parking:
        conditions.append(_is_truthy_sql("has_free_parking"))

    if hard.require_garage_parking:
        conditions.append(_is_truthy_sql("has_garage_parking"))

    if hard.require_street_parking:
        conditions.append(_is_truthy_sql("has_street_parking"))

    if hard.require_reserved_parking:
        conditions.append(_is_truthy_sql("has_reserved_parking"))

    if hard.require_covered_parking:
        conditions.append(_is_truthy_sql("has_covered_parking"))

    if hard.require_surface_lot_parking:
        conditions.append(_is_truthy_sql("has_surface_lot_parking"))

    if hard.require_laundry:
        conditions.append(_is_truthy_sql("has_any_laundry"))

    if hard.require_furnished:
        conditions.append(_is_truthy_sql("has_furnished"))

    if hard.require_pets_allowed:
        conditions.append(
            f"({_is_truthy_sql('pets_allowed')} OR {_is_truthy_sql('cats_allowed')} OR {_is_truthy_sql('dogs_allowed')})"
        )

    if hard.require_cats_allowed:
        conditions.append(_is_truthy_sql("cats_allowed"))

    if hard.require_dogs_allowed:
        conditions.append(_is_truthy_sql("dogs_allowed"))

    if hard.exclude_contact_only:
        conditions.append(_is_not_truthy_sql("availability_requires_contact"))

    if hard.exclude_unavailable:
        conditions.append(_is_not_truthy_sql("availability_not_available"))

    if conditions:
        sql = f"{sql} WHERE " + " AND ".join(conditions)

    return sql, params


def load_listing_features(*, hard=None, engine=None, columns: list[str] | None = None) -> pd.DataFrame:
    engine = engine or get_engine()
    sql, params = _build_listing_features_query(hard=hard, columns=columns)
    df = pd.read_sql(text(sql), engine, params=params)
    return prepare_listing_features(df)


def drop_sparse_duplicate_listings(df: pd.DataFrame) -> pd.DataFrame:
    prepared = df.copy()

    group_cols = [
        column
        for column in ["property_id", "address", "link"]
        if column in prepared.columns
    ]
    if not group_cols:
        group_cols = [
            column
            for column in ["property_name", "address"]
            if column in prepared.columns
        ]
    if not group_cols:
        return prepared

    signal_parts: list[pd.Series] = []

    for column in ["bedrooms", "bathrooms", "price", "max_occupants"]:
        if column in prepared.columns:
            signal_parts.append(pd.to_numeric(prepared[column], errors="coerce").notna())

    if "availability" in prepared.columns:
        availability = prepared["availability"].astype("string")
        signal_parts.append(
            ~(
                availability.isna()
                | availability.str.strip().eq("")
                | availability.str.lower().isin(["nan", "none", "null"])
            )
        )

    if not signal_parts:
        return prepared

    signal_frame = pd.concat(signal_parts, axis=1)
    has_listing_signal = signal_frame.any(axis=1)

    if has_listing_signal.all():
        return prepared

    group_has_signal = (
        prepared.assign(_has_listing_signal=has_listing_signal)
        .groupby(group_cols, dropna=False)["_has_listing_signal"]
        .transform("any")
    )

    keep_mask = has_listing_signal | ~group_has_signal
    return prepared.loc[keep_mask].reset_index(drop=True)


def prepare_listing_features(df: pd.DataFrame) -> pd.DataFrame:
    prepared = df.copy()

    for column in NUMERIC_COLUMNS:
        if column in prepared.columns:
            prepared[column] = pd.to_numeric(prepared[column], errors="coerce")

    for column in BOOLEAN_COLUMNS:
        if column in prepared.columns:
            prepared[column] = (
                prepared[column]
                .fillna(False)
                .astype(bool)
            )

    for column in DATE_COLUMNS:
        if column in prepared.columns:
            prepared[column] = pd.to_datetime(prepared[column], errors="coerce")

    prepared = drop_sparse_duplicate_listings(prepared)
    ensure_required_columns(prepared)
    return prepared


def ensure_required_columns(df: pd.DataFrame) -> None:
    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        missing_text = ", ".join(sorted(missing))
        raise ValueError(f"listing_features is missing required columns: {missing_text}")


def effective_total_monthly_cost(df: pd.DataFrame) -> pd.Series:
    total_cost = pd.to_numeric(df.get("total_monthly_cost"), errors="coerce")
    base_price = pd.to_numeric(df.get("price"), errors="coerce")
    return total_cost.fillna(base_price)


def clip_score(series: pd.Series) -> pd.Series:
    return series.fillna(0.0).clip(lower=0.0, upper=1.0)


def score_lower_is_better(series: pd.Series, target: float | None = None) -> pd.Series:
    values = pd.to_numeric(series, errors="coerce")
    scores = pd.Series(0.0, index=values.index, dtype=float)
    valid = values.dropna()

    if valid.empty:
        return scores

    if target is None:
        min_value = valid.min()
        max_value = valid.max()
        if min_value == max_value:
            scores.loc[valid.index] = 1.0
        else:
            scores.loc[valid.index] = 1 - ((valid - min_value) / (max_value - min_value))
        return clip_score(scores)

    target = float(target)
    below = valid[valid <= target]
    above = valid[valid > target]

    if not below.empty:
        best_below = below.min()
        span = max(target - best_below, 1.0)
        scores.loc[below.index] = 0.7 + (0.3 * (1 - ((below - best_below) / span)))

    if not above.empty:
        worst_above = above.max()
        span = max(worst_above - target, 1.0)
        scores.loc[above.index] = 0.7 * (1 - ((above - target) / span))

    return clip_score(scores)


def score_higher_is_better(series: pd.Series) -> pd.Series:
    values = pd.to_numeric(series, errors="coerce")
    scores = pd.Series(0.0, index=values.index, dtype=float)
    valid = values.dropna()

    if valid.empty:
        return scores

    min_value = valid.min()
    max_value = valid.max()
    if min_value == max_value:
        scores.loc[valid.index] = 1.0
    else:
        scores.loc[valid.index] = (valid - min_value) / (max_value - min_value)
    return clip_score(scores)


def weighted_boolean_score(df: pd.DataFrame, feature_weights: dict[str, float]) -> pd.Series:
    score = pd.Series(0.0, index=df.index, dtype=float)
    total_weight = sum(max(weight, 0.0) for weight in feature_weights.values())

    if total_weight == 0:
        return score

    for column, weight in feature_weights.items():
        if weight <= 0 or column not in df.columns:
            continue
        score += df[column].astype(bool).astype(float) * weight

    return clip_score(score / total_weight)


def average_scores(*scores: pd.Series) -> pd.Series:
    if not scores:
        raise ValueError("average_scores requires at least one score series")

    frame = pd.concat(scores, axis=1)
    return clip_score(frame.mean(axis=1))


def combine_weighted_scores(score_map: dict[str, pd.Series], weights: dict[str, float]) -> pd.Series:
    combined = pd.Series(0.0, index=next(iter(score_map.values())).index, dtype=float)
    for component, series in score_map.items():
        combined += clip_score(series) * weights.get(component, 0.0)
    return clip_score(combined)


def similarity_to_reference(
    candidates: pd.DataFrame,
    reference: pd.Series,
    *,
    numeric_weights: dict[str, float] | None = None,
    boolean_weights: dict[str, float] | None = None,
) -> pd.Series:
    numeric_weights = numeric_weights or SIMILARITY_NUMERIC_WEIGHTS
    boolean_weights = boolean_weights or SIMILARITY_BOOLEAN_WEIGHTS

    score = pd.Series(0.0, index=candidates.index, dtype=float)
    total_weight = 0.0

    for column, weight in numeric_weights.items():
        if weight <= 0 or column not in candidates.columns or column not in reference.index:
            continue

        reference_value = pd.to_numeric(pd.Series([reference[column]]), errors="coerce").iloc[0]
        if pd.isna(reference_value):
            continue

        values = pd.to_numeric(candidates[column], errors="coerce")
        valid = values.dropna()
        if valid.empty:
            continue

        min_value = min(valid.min(), reference_value)
        max_value = max(valid.max(), reference_value)
        if min_value == max_value:
            column_score = pd.Series(1.0, index=candidates.index, dtype=float)
        else:
            column_score = 1 - ((values - reference_value).abs() / (max_value - min_value))
        score += clip_score(column_score) * weight
        total_weight += weight

    for column, weight in boolean_weights.items():
        if weight <= 0 or column not in candidates.columns or column not in reference.index:
            continue

        reference_value = bool(reference[column])
        column_score = (
            candidates[column].fillna(False).astype(bool) == reference_value
        ).astype(float)
        score += column_score * weight
        total_weight += weight

    if total_weight == 0:
        return pd.Series(0.0, index=candidates.index, dtype=float)

    return clip_score(score / total_weight)


def average_reference_similarity(
    candidates: pd.DataFrame,
    references: pd.DataFrame | None,
) -> pd.Series:
    if references is None or references.empty:
        return pd.Series(0.0, index=candidates.index, dtype=float)

    scores = [
        similarity_to_reference(candidates, reference)
        for _, reference in references.iterrows()
    ]
    return average_scores(*scores)
