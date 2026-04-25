import os
import sys
from datetime import date
from dataclasses import asdict, replace
from pathlib import Path

import pandas as pd
from flask import Flask, jsonify, redirect, render_template, request, session, url_for
from sqlalchemy import text
from sqlalchemy.engine import make_url

from model import DATABASE_URL, check_database_connection, get_engine

AIRFLOW_ROOT = Path(__file__).resolve().parent / "airflow"
if str(AIRFLOW_ROOT) not in sys.path:
    sys.path.append(str(AIRFLOW_ROOT))

from recommendation.preference import RecommendationRequest
from recommendation.features import (
    drop_sparse_duplicate_listings,
    effective_total_monthly_cost,
    load_listing_features,
)
from recommendation.ranker import apply_hard_constraints, rank_listings
from llm import ChatState, handle_chat_message, llm_prefs_to_recommendation_request

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "housing-rec-dev")

STATE_SESSION_KEY = "recommendation_state"
CHAT_STATE_SESSION_KEY = "chat_state"
CHAT_HISTORY_SESSION_KEY = "chat_history"

PRIORITY_FIELDS = [
    {"key": "cost", "label": "Monthly cost"},
    {"key": "distance", "label": "Distance from campus"},
    {"key": "availability", "label": "Move-in timing"},
    {"key": "amenities", "label": "Apartment perks"},
    {"key": "move_in", "label": "Move-in costs"},
    {"key": "pets", "label": "Pet friendliness"},
    {"key": "utilities", "label": "Included utilities"},
    {"key": "value", "label": "Value for the space"},
]

AMENITY_FIELDS = [
    {"key": "parking", "label": "Parking"},
    {"key": "laundry", "label": "Laundry"},
    {"key": "gym", "label": "Gym"},
    {"key": "furnished", "label": "Furnished"},
    {"key": "air_conditioning", "label": "Air conditioning"},
    {"key": "workspace", "label": "Study or work space"},
    {"key": "transportation", "label": "Shuttle or transit access"},
]

DEFAULT_FORM_VALUES = {
    "limit": "10",
    "min_bedrooms": "",
    "party_size": "",
    "monthly_budget": "2000",
    "monthly_budget_must": False,
    "move_in_budget": "",
    "move_in_budget_must": False,
    "distance": "1.5",
    "distance_must": False,
    "move_in_by": "",
    "move_in_by_must": False,
    "need_parking": False,
    "need_free_parking": False,
    "need_garage_parking": False,
    "need_street_parking": False,
    "need_reserved_parking": False,
    "need_covered_parking": False,
    "need_surface_lot_parking": False,
    "need_laundry": False,
    "need_furnished": False,
    "need_pets": False,
    "need_cats": False,
    "need_dogs": False,
    "skip_contact_only": False,
    "skip_unavailable": False,
    "priority_cost": "1",
    "priority_distance": "2",
    "priority_availability": "3",
    "priority_amenities": "4",
    "priority_move_in": "5",
    "priority_pets": "6",
    "priority_utilities": "7",
    "priority_value": "8",
    "amenity_priority_parking": "1",
    "amenity_priority_laundry": "2",
    "amenity_priority_gym": "5",
    "amenity_priority_furnished": "4",
    "amenity_priority_air_conditioning": "3",
    "amenity_priority_workspace": "6",
    "amenity_priority_transportation": "7",
}

AMENITY_DISPLAY_NAMES = {
    "pool": "Pool",
    "gym": "Gym",
    "laundry_in_unit": "Laundry in Unit",
    "laundry_shared": "Shared Laundry",
    "parking": "Parking",
    "pet_friendly": "Pet Friendly",
    "balcony_patio_deck": "Balcony / Patio / Deck",
    "air_conditioning": "Air Conditioning",
    "heating": "Heating",
    "internet_wifi": "Internet / Wi-Fi",
    "furnished": "Furnished",
    "storage": "Storage",
    "outdoor_space": "Outdoor Space",
    "appliances_kitchen": "Kitchen Appliances",
    "flooring": "Flooring",
    "accessibility": "Accessibility",
    "security_access": "Security / Access",
    "workspace_business": "Workspace / Business Center",
    "package_mail": "Package / Mail",
    "transportation": "Transportation",
    "sports_recreation": "Sports / Recreation",
    "utilities_included": "Utilities Included",
    "management_services": "Management Services",
}

AMENITY_ORDER = [
    "parking",
    "laundry_in_unit",
    "laundry_shared",
    "gym",
    "pool",
    "furnished",
    "air_conditioning",
    "heating",
    "internet_wifi",
    "appliances_kitchen",
    "balcony_patio_deck",
    "pet_friendly",
    "storage",
    "outdoor_space",
    "workspace_business",
    "package_mail",
    "transportation",
    "sports_recreation",
    "utilities_included",
    "management_services",
    "flooring",
    "accessibility",
    "security_access",
]
AMENITY_ORDER_INDEX = {key: index for index, key in enumerate(AMENITY_ORDER)}


def _checkbox_value(form, key: str) -> bool:
    return form.get(key) == "on"


def _empty_feedback() -> dict[str, list[int]]:
    return {"love": [], "like": [], "hate": []}


def _empty_chat_history() -> list[dict]:
    return [
        {
            "role": "assistant",
            "content": "Tell me what you want in plain English, and I can turn it into a housing search.",
        }
    ]


def _priority_options(fields: list[dict[str, str]]) -> list[int]:
    return list(range(1, len(fields) + 1))


def _build_form_values(form=None) -> dict:
    values = DEFAULT_FORM_VALUES.copy()
    if form is None:
        return values

    for key, default_value in values.items():
        if isinstance(default_value, bool):
            values[key] = _checkbox_value(form, key)
        else:
            values[key] = form.get(key, default_value)
    return values


def _build_form_values_from_llm_prefs(prefs) -> dict:
    values = DEFAULT_FORM_VALUES.copy()

    if prefs.limit:
        values["limit"] = str(prefs.limit)
    if prefs.min_bedrooms is not None:
        values["min_bedrooms"] = str(prefs.min_bedrooms)
    if prefs.party_size is not None:
        values["party_size"] = str(prefs.party_size)
    if prefs.max_budget is not None:
        values["monthly_budget"] = str(int(prefs.max_budget) if float(prefs.max_budget).is_integer() else prefs.max_budget)
        values["monthly_budget_must"] = True
    elif prefs.target_budget is not None:
        values["monthly_budget"] = str(int(prefs.target_budget) if float(prefs.target_budget).is_integer() else prefs.target_budget)
    if prefs.move_in_budget is not None:
        values["move_in_budget"] = str(int(prefs.move_in_budget) if float(prefs.move_in_budget).is_integer() else prefs.move_in_budget)
        values["move_in_budget_must"] = True
    if prefs.max_distance is not None:
        values["distance"] = str(prefs.max_distance)
        values["distance_must"] = True
    if getattr(prefs, "available_by", None) is not None:
        values["move_in_by"] = prefs.available_by.isoformat()
        values["move_in_by_must"] = True

    values["need_parking"] = prefs.require_parking
    values["need_laundry"] = prefs.require_laundry
    values["need_furnished"] = prefs.require_furnished
    values["need_pets"] = prefs.require_pets_allowed
    values["need_cats"] = prefs.require_cats_allowed
    values["need_dogs"] = prefs.require_dogs_allowed

    return values


def _as_int(value, default: int | None = None) -> int | None:
    if value in (None, ""):
        return default
    return int(value)


def _as_float(value, default: float | None = None) -> float | None:
    if value in (None, ""):
        return default
    return float(value)


def _days_until(value: str) -> int | None:
    if not value:
        return None
    try:
        selected_date = date.fromisoformat(value)
    except ValueError:
        return None
    return max((selected_date - date.today()).days, 0)


def _rankings_to_weights(rankings: dict[str, int]) -> dict[str, float]:
    if not rankings:
        return {}

    max_rank = max(rankings.values())
    return {
        key: float((max_rank - rank + 1) ** 2)
        for key, rank in rankings.items()
    }


def _ordered_ranked_fields(
    fields: list[dict[str, str]],
    form_values: dict,
    prefix: str,
) -> list[dict[str, str | int]]:
    ordered = []
    for index, field in enumerate(fields, start=1):
        rank = _as_int(form_values.get(f"{prefix}{field['key']}"), index) or index
        ordered.append({**field, "rank": rank, "default_rank": index})

    ordered.sort(key=lambda field: (int(field["rank"]), int(field["default_rank"])))
    for index, field in enumerate(ordered, start=1):
        field["rank"] = index
    return ordered


def _build_request_payload(form_values: dict) -> dict:
    component_rankings = {
        field["key"]: _as_int(form_values.get(f"priority_{field['key']}"), index + 1) or (index + 1)
        for index, field in enumerate(PRIORITY_FIELDS)
    }
    amenity_rankings = {
        field["key"]: _as_int(form_values.get(f"amenity_priority_{field['key']}"), index + 1) or (index + 1)
        for index, field in enumerate(AMENITY_FIELDS)
    }

    desired_days = _days_until(form_values.get("move_in_by", ""))

    return {
        "limit": form_values.get("limit") or DEFAULT_FORM_VALUES["limit"],
        "hard": {
            "min_bedrooms": form_values.get("min_bedrooms"),
            "party_size": form_values.get("party_size"),
            "max_budget": form_values.get("monthly_budget") if form_values.get("monthly_budget_must") else None,
            "max_move_in_cost": form_values.get("move_in_budget") if form_values.get("move_in_budget_must") else None,
            "max_distance": form_values.get("distance") if form_values.get("distance_must") else None,
            "available_by": form_values.get("move_in_by") if form_values.get("move_in_by_must") else None,
            "require_parking": form_values.get("need_parking"),
            "require_free_parking": form_values.get("need_free_parking"),
            "require_garage_parking": form_values.get("need_garage_parking"),
            "require_street_parking": form_values.get("need_street_parking"),
            "require_reserved_parking": form_values.get("need_reserved_parking"),
            "require_covered_parking": form_values.get("need_covered_parking"),
            "require_surface_lot_parking": form_values.get("need_surface_lot_parking"),
            "require_laundry": form_values.get("need_laundry"),
            "require_furnished": form_values.get("need_furnished"),
            "require_pets_allowed": form_values.get("need_pets"),
            "require_cats_allowed": form_values.get("need_cats"),
            "require_dogs_allowed": form_values.get("need_dogs"),
            "exclude_contact_only": form_values.get("skip_contact_only"),
            "exclude_unavailable": form_values.get("skip_unavailable"),
        },
        "soft": {
            "budget_target": form_values.get("monthly_budget"),
            "move_in_budget_target": form_values.get("move_in_budget"),
            "distance_target": form_values.get("distance"),
            "desired_days_until_available": desired_days,
            "weights": _rankings_to_weights(component_rankings),
            "amenities": _rankings_to_weights(amenity_rankings),
        },
    }


def _listing_signature_columns(df: pd.DataFrame) -> list[str]:
    return [
        column
        for column in [
            "property_id",
            "property_name",
            "address",
            "bedrooms",
            "bathrooms",
            "price",
            "sqft",
            "availability",
            "max_occupants",
            "link",
        ]
        if column in df.columns
    ]


def _dedupe_results(df: pd.DataFrame) -> pd.DataFrame:
    dedupe_cols = _listing_signature_columns(df)
    if not dedupe_cols:
        return df
    return df.drop_duplicates(subset=dedupe_cols).reset_index(drop=True)


def _availability_display(row: pd.Series) -> str:
    if row.get("is_available_now"):
        return "Available now"
    if row.get("availability_requires_contact"):
        return "Contact property"
    if row.get("availability_not_available"):
        return "Not available"
    if pd.notna(row.get("availability_date")):
        return pd.to_datetime(row["availability_date"]).strftime("%b %d, %Y")
    if row.get("availability"):
        return str(row["availability"])
    return "Unknown"


def _format_currency(value) -> str | None:
    if pd.isna(value):
        return None
    return f"${float(value):,.0f}"


def _null_if_na(value):
    return None if pd.isna(value) else value


def _format_decimal(value: float | int | None) -> str | None:
    if value is None:
        return None
    number = float(value)
    if number.is_integer():
        return str(int(number))
    return f"{number:.1f}".rstrip("0").rstrip(".")


def _pluralize(count: int, singular: str, plural: str | None = None) -> str:
    if count == 1:
        return singular
    return plural or f"{singular}s"


def _build_suggestion(
    *,
    title: str,
    count: int,
    ranked: pd.DataFrame,
) -> dict | None:
    ranked = _dedupe_results(ranked)
    if ranked.empty or count <= 0:
        return None

    top = ranked.iloc[0]
    property_name = top.get("property_name") or "a listing"
    detail = f"You would see {count} {_pluralize(count, 'listing')}, including {property_name}."
    return {
        "title": title,
        "detail": detail,
        "count": count,
        "example_name": top.get("property_name"),
        "example_link": top.get("link"),
    }


def _amenity_display_name(key: str) -> str:
    return AMENITY_DISPLAY_NAMES.get(
        key,
        key.replace("_", " ").replace("/", " / ").title(),
    )


def _load_property_amenities(property_id: int) -> list[dict]:
    sql = text(
        """
        SELECT amenity_name, raw_value
        FROM public.property_amenity
        WHERE property_id = :property_id
        ORDER BY amenity_name NULLS LAST, raw_value NULLS LAST
        """
    )
    frame = pd.read_sql(sql, get_engine(), params={"property_id": property_id})
    if frame.empty:
        return []

    grouped: dict[str, dict] = {}
    for _, row in frame.iterrows():
        amenity_key = _null_if_na(row.get("amenity_name"))
        if not amenity_key:
            continue

        entry = grouped.setdefault(
            amenity_key,
            {
                "key": amenity_key,
                "name": _amenity_display_name(amenity_key),
                "specifics": [],
            },
        )

        raw_value = _null_if_na(row.get("raw_value"))
        if raw_value is None:
            continue

        raw_text = str(raw_value).strip()
        if raw_text and raw_text not in entry["specifics"]:
            entry["specifics"].append(raw_text)

    amenities = list(grouped.values())
    for amenity in amenities:
        amenity["specifics"].sort(key=str.lower)

    amenities.sort(
        key=lambda amenity: (
            AMENITY_ORDER_INDEX.get(amenity["key"], len(AMENITY_ORDER_INDEX)),
            amenity["name"].lower(),
        )
    )
    return amenities


def _serialize_results(df: pd.DataFrame, feedback: dict[str, list[int]]) -> list[dict]:
    feedback_lookup = {}
    for reaction, listing_ids in feedback.items():
        for listing_id in listing_ids:
            feedback_lookup[listing_id] = reaction

    rows = []
    for _, row in df.iterrows():
        listing_id = int(row["listing_id"]) if pd.notna(row.get("listing_id")) else None
        rows.append(
            {
                "listing_id": listing_id,
                "property_id": None if pd.isna(row.get("property_id")) else int(float(row["property_id"])),
                "property_name": row.get("property_name"),
                "address": row.get("address"),
                "link": row.get("link"),
                "match_percent": int(round(float(row.get("final_score", 0.0)) * 100)),
                "match_reasons": row.get("match_reasons") or "",
                "feedback_note": row.get("feedback_note"),
                "availability_display": _availability_display(row),
                "price": _format_currency(row.get("price")),
                "total_monthly_cost": _format_currency(row.get("effective_total_monthly_cost")),
                "move_in_cost": _format_currency(row.get("move_in_cost")),
                "distance": None if pd.isna(row.get("distance")) else f"{float(row['distance']):.1f} mi",
                "bedrooms": row.get("bedrooms"),
                "bathrooms": row.get("bathrooms"),
                "sqft": None if pd.isna(row.get("sqft")) else f"{int(float(row['sqft'])):,} sqft",
                "max_occupants": None if pd.isna(row.get("max_occupants")) else int(float(row["max_occupants"])),
                "has_parking": bool(row.get("has_parking")),
                "has_any_laundry": bool(row.get("has_any_laundry")),
                "has_gym": bool(row.get("has_gym")),
                "has_furnished": bool(row.get("has_furnished")),
                "pets_allowed": bool(row.get("pets_allowed")) or bool(row.get("cats_allowed")) or bool(row.get("dogs_allowed")),
                "user_reaction": feedback_lookup.get(listing_id),
            }
        )
    return rows


def _load_browse_listing_frame() -> pd.DataFrame:
    sql = text(
        """
        SELECT *
        FROM (
            SELECT DISTINCT ON (
                property_id,
                address,
                bedrooms,
                bathrooms,
                price,
                sqft,
                availability,
                max_occupants,
                link
            )
                listing_id,
                property_id,
                property_name,
                housing_type,
                distance,
                link,
                address,
                bedrooms,
                bathrooms,
                price,
                sqft,
                availability,
                max_occupants,
                availability_date,
                days_until_available,
                is_available_now,
                availability_requires_contact,
                availability_not_available,
                total_monthly_cost,
                move_in_cost,
                has_parking,
                has_any_laundry,
                has_gym,
                has_furnished,
                pets_allowed,
                cats_allowed,
                dogs_allowed
            FROM public.listing_features
            ORDER BY
                property_id,
                address,
                bedrooms,
                bathrooms,
                price,
                sqft,
                availability,
                max_occupants,
                link,
                listing_id
        ) AS browse_listing
        ORDER BY distance NULLS LAST, property_name NULLS LAST, price NULLS LAST
        """
    )
    frame = pd.read_sql(sql, get_engine())
    frame = drop_sparse_duplicate_listings(frame)
    sort_columns = [column for column in ["distance", "property_name", "price"] if column in frame.columns]
    if sort_columns:
        ascending = [True] * len(sort_columns)
        frame = frame.sort_values(by=sort_columns, ascending=ascending, na_position="last")
    return frame.reset_index(drop=True)


def _serialize_browse_listings(df: pd.DataFrame) -> list[dict]:
    rows = []
    for _, row in df.iterrows():
        rows.append(
            {
                "listing_id": None if pd.isna(row.get("listing_id")) else int(float(row["listing_id"])),
                "property_id": None if pd.isna(row.get("property_id")) else int(float(row["property_id"])),
                "property_name": _null_if_na(row.get("property_name")),
                "housing_type": _null_if_na(row.get("housing_type")),
                "address": _null_if_na(row.get("address")),
                "link": _null_if_na(row.get("link")),
                "availability_display": _availability_display(row),
                "availability_raw": _null_if_na(row.get("availability")),
                "days_until_available": None if pd.isna(row.get("days_until_available")) else int(float(row["days_until_available"])),
                "is_available_now": bool(row.get("is_available_now")),
                "availability_requires_contact": bool(row.get("availability_requires_contact")),
                "availability_not_available": bool(row.get("availability_not_available")),
                "price": None if pd.isna(row.get("price")) else float(row["price"]),
                "price_display": _format_currency(row.get("price")),
                "total_monthly_cost": None if pd.isna(row.get("total_monthly_cost")) else float(row["total_monthly_cost"]),
                "total_monthly_cost_display": _format_currency(row.get("total_monthly_cost")),
                "move_in_cost": None if pd.isna(row.get("move_in_cost")) else float(row["move_in_cost"]),
                "move_in_cost_display": _format_currency(row.get("move_in_cost")),
                "distance": None if pd.isna(row.get("distance")) else float(row["distance"]),
                "distance_display": None if pd.isna(row.get("distance")) else f"{float(row['distance']):.1f} mi",
                "bedrooms": None if pd.isna(row.get("bedrooms")) else float(row["bedrooms"]),
                "bathrooms": None if pd.isna(row.get("bathrooms")) else float(row["bathrooms"]),
                "sqft": None if pd.isna(row.get("sqft")) else int(float(row["sqft"])),
                "max_occupants": None if pd.isna(row.get("max_occupants")) else int(float(row["max_occupants"])),
                "has_parking": bool(row.get("has_parking")),
                "has_any_laundry": bool(row.get("has_any_laundry")),
                "has_gym": bool(row.get("has_gym")),
                "has_furnished": bool(row.get("has_furnished")),
                "pets_allowed": bool(row.get("pets_allowed")) or bool(row.get("cats_allowed")) or bool(row.get("dogs_allowed")),
                "cats_allowed": bool(row.get("cats_allowed")),
                "dogs_allowed": bool(row.get("dogs_allowed")),
            }
        )
    return rows


def _load_recommendation_source(request: RecommendationRequest | None = None) -> pd.DataFrame:
    hard = request.hard if request is not None else None
    return load_listing_features(hard=hard)


def _relaxation_candidates(
    source: pd.DataFrame,
    request: RecommendationRequest,
) -> list[dict]:
    hard = request.hard
    suggestions: list[dict] = []

    def evaluate(modified_hard, title: str) -> None:
        filtered = _dedupe_results(apply_hard_constraints(source, modified_hard))
        if filtered.empty:
            return

        ranked = rank_listings(replace(request, hard=modified_hard), df=source)
        suggestion = _build_suggestion(title=title, count=len(filtered), ranked=ranked)
        if suggestion:
            suggestions.append(suggestion)

    if hard.max_total_monthly_cost is not None:
        relaxed_hard = replace(hard, max_total_monthly_cost=None)
        pool = _dedupe_results(apply_hard_constraints(source, relaxed_hard))
        monthly_cost = effective_total_monthly_cost(pool).dropna()
        monthly_cost = monthly_cost.loc[monthly_cost > hard.max_total_monthly_cost]
        if not monthly_cost.empty:
            target_budget = float(monthly_cost.min())
            evaluate(
                replace(hard, max_total_monthly_cost=target_budget),
                f"If your monthly budget moved to {_format_currency(target_budget)}",
            )

    if hard.max_move_in_cost is not None:
        relaxed_hard = replace(hard, max_move_in_cost=None)
        pool = _dedupe_results(apply_hard_constraints(source, relaxed_hard))
        move_in = pd.to_numeric(pool.get("move_in_cost"), errors="coerce").dropna()
        move_in = move_in.loc[move_in > hard.max_move_in_cost]
        if not move_in.empty:
            target_move_in = float(move_in.min())
            evaluate(
                replace(hard, max_move_in_cost=target_move_in),
                f"If your move-in budget moved to {_format_currency(target_move_in)}",
            )

    if hard.max_distance is not None:
        relaxed_hard = replace(hard, max_distance=None)
        pool = _dedupe_results(apply_hard_constraints(source, relaxed_hard))
        distances = pd.to_numeric(pool.get("distance"), errors="coerce").dropna()
        distances = distances.loc[distances > hard.max_distance]
        if not distances.empty:
            target_distance = float(distances.min())
            evaluate(
                replace(hard, max_distance=target_distance),
                f"If you expanded your campus distance to {target_distance:.1f} miles",
            )

    if hard.min_bedrooms is not None:
        relaxed_hard = replace(hard, min_bedrooms=None)
        pool = _dedupe_results(apply_hard_constraints(source, relaxed_hard))
        bedrooms = pd.to_numeric(pool.get("bedrooms"), errors="coerce").dropna()
        bedrooms = bedrooms.loc[bedrooms < hard.min_bedrooms]
        if not bedrooms.empty:
            target_bedrooms = float(bedrooms.max())
            evaluate(
                replace(hard, min_bedrooms=target_bedrooms),
                f"If you lowered the bedroom minimum to {_format_decimal(target_bedrooms)}",
            )

    if hard.party_size is not None:
        relaxed_hard = replace(hard, party_size=None)
        pool = _dedupe_results(apply_hard_constraints(source, relaxed_hard))
        occupants = pd.to_numeric(pool.get("max_occupants"), errors="coerce").dropna()
        occupants = occupants.loc[occupants < hard.party_size]
        if not occupants.empty:
            target_party_size = int(occupants.max())
            evaluate(
                replace(hard, party_size=target_party_size),
                f"If only {target_party_size} {_pluralize(target_party_size, 'person', 'people')} needed to fit",
            )

    if hard.available_by is not None:
        relaxed_hard = replace(hard, available_by=None)
        pool = _dedupe_results(apply_hard_constraints(source, relaxed_hard))
        available_dates = pd.to_datetime(pool.get("availability_date"), errors="coerce").dropna()
        later_dates = available_dates.loc[available_dates.dt.date > hard.available_by]
        if not later_dates.empty:
            target_date = later_dates.dt.date.min()
            evaluate(
                replace(hard, available_by=target_date),
                f"If your move-in date shifted to {target_date.strftime('%b %d, %Y')}",
            )

    boolean_relaxations = [
        ("require_parking", "If parking was optional"),
        ("require_free_parking", "If free parking was optional"),
        ("require_garage_parking", "If garage parking was optional"),
        ("require_street_parking", "If street parking was optional"),
        ("require_reserved_parking", "If reserved parking was optional"),
        ("require_covered_parking", "If covered parking was optional"),
        ("require_surface_lot_parking", "If surface lot parking was optional"),
        ("require_laundry", "If laundry was optional"),
        ("require_furnished", "If furnished was optional"),
        ("require_pets_allowed", "If pet-friendly was optional"),
        ("require_cats_allowed", "If cats did not have to be allowed"),
        ("require_dogs_allowed", "If dogs did not have to be allowed"),
        ("exclude_contact_only", "If contact-only listings were allowed"),
        ("exclude_unavailable", "If unavailable listings were allowed"),
    ]

    for attr_name, title in boolean_relaxations:
        if getattr(hard, attr_name):
            evaluate(replace(hard, **{attr_name: False}), title)

    unique: list[dict] = []
    seen_titles: set[str] = set()
    for suggestion in sorted(suggestions, key=lambda item: item["detail"], reverse=False):
        if suggestion["title"] in seen_titles:
            continue
        seen_titles.add(suggestion["title"])
        unique.append(suggestion)

    unique.sort(key=lambda item: item["count"], reverse=True)
    return unique[:4]


def _get_state() -> dict | None:
    state = session.get(STATE_SESSION_KEY)
    if not state:
        return None
    state.setdefault("feedback", _empty_feedback())
    merged_form_values = DEFAULT_FORM_VALUES.copy()
    merged_form_values.update(state.get("form_values") or {})
    state["form_values"] = merged_form_values
    return state


def _save_state(state: dict) -> None:
    session[STATE_SESSION_KEY] = state
    session.modified = True


def _get_chat_state() -> ChatState:
    raw_state = session.get(CHAT_STATE_SESSION_KEY)
    if not raw_state:
        return ChatState()
    return ChatState(**raw_state)


def _save_chat_state(state: ChatState) -> None:
    session[CHAT_STATE_SESSION_KEY] = state.model_dump()
    session.modified = True


def _get_chat_history() -> list[dict]:
    history = session.get(CHAT_HISTORY_SESSION_KEY)
    if not history:
        return _empty_chat_history()
    return history


def _save_chat_history(history: list[dict]) -> None:
    session[CHAT_HISTORY_SESSION_KEY] = history
    session.modified = True


def _sync_recommendation_state_from_chat(chat_state: ChatState) -> str | None:
    prefs = chat_state.preferences
    request_obj = llm_prefs_to_recommendation_request(prefs)
    available_by = (
        request_obj.hard.available_by.isoformat()
        if request_obj.hard.available_by is not None
        else None
    )
    payload = {
        "hard": {
            **asdict(request_obj.hard),
            "available_by": available_by,
        },
        "soft": {
            "budget_target": request_obj.soft.budget_target,
            "move_in_budget_target": request_obj.soft.move_in_budget_target,
            "distance_target": request_obj.soft.distance_target,
            "desired_days_until_available": request_obj.soft.desired_days_until_available,
            "weights": asdict(request_obj.soft.weights),
            "amenities": asdict(request_obj.soft.amenities),
        },
        "limit": request_obj.limit,
    }
    state = {
        "form_values": _build_form_values_from_llm_prefs(prefs),
        "payload": payload,
        "feedback": chat_state.feedback.to_ranker_feedback(),
    }
    _save_state(state)
    return url_for("results")


def _feedback_summary(feedback: dict[str, list[int]]) -> dict[str, int]:
    return {reaction: len(values) for reaction, values in feedback.items()}


def _reacted_listing_ids(feedback: dict[str, list[int]]) -> set[int]:
    reacted_ids: set[int] = set()
    for listing_ids in feedback.values():
        for listing_id in listing_ids:
            try:
                reacted_ids.add(int(listing_id))
            except (TypeError, ValueError):
                continue
    return reacted_ids


def _update_feedback(state: dict, listing_id_value: str | None, reaction: str | None) -> None:
    if reaction not in {"love", "like", "hate"}:
        return

    try:
        listing_id = int(listing_id_value)
    except (TypeError, ValueError):
        return

    feedback = state.setdefault("feedback", _empty_feedback())
    for values in feedback.values():
        while listing_id in values:
            values.remove(listing_id)
    feedback[reaction].append(listing_id)


def _select_results_for_display(
    ranked: pd.DataFrame,
    feedback: dict[str, list[int]],
    requested_limit: int,
) -> tuple[pd.DataFrame, str | None]:
    if ranked.empty:
        return ranked, None

    reacted_ids = _reacted_listing_ids(feedback)
    if not reacted_ids or "listing_id" not in ranked.columns:
        return ranked.head(requested_limit).reset_index(drop=True), None

    unseen_ranked = ranked.loc[~ranked["listing_id"].isin(reacted_ids)].copy()
    if len(unseen_ranked) >= requested_limit:
        return unseen_ranked.head(requested_limit).reset_index(drop=True), None

    if not unseen_ranked.empty:
        remaining_slots = max(requested_limit - len(unseen_ranked), 0)
        backfill = ranked.loc[ranked["listing_id"].isin(reacted_ids)].head(remaining_slots)
        combined = pd.concat([unseen_ranked, backfill], axis=0).head(requested_limit)
        return (
            combined.reset_index(drop=True),
            "Showing fresh matches first, plus a few listings you already reacted to so the page stays full.",
        )

    return (
        ranked.head(requested_limit).reset_index(drop=True),
        "You have already reacted to the current recommendations. Keeping your top matches visible while feedback reranks the pool.",
    )


def _run_recommendations(state: dict, skip_filter: bool = False) -> tuple[list[dict], int, int, list[dict], str | None, str | None]:
    payload = state["payload"]
    feedback = state.get("feedback", _empty_feedback())
    recommendation_request = RecommendationRequest.from_dict(payload)
    requested_limit = recommendation_request.limit
    reaction_count = len(_reacted_listing_ids(feedback))
    recommendation_request.limit = max(
        requested_limit + reaction_count + 5,
        requested_limit * 6,
        requested_limit,
        30,
    )
    source = _load_recommendation_source(recommendation_request)

    ranked = rank_listings(recommendation_request, df=source, feedback=feedback)
    ranked = _dedupe_results(ranked).reset_index(drop=True)
    total_match_count = len(ranked)
    
    if skip_filter:
        display_ranked = ranked
        results_note = None
    else: 
        display_ranked, results_note = _select_results_for_display(ranked, feedback, requested_limit)
    suggestions = []
    if display_ranked.empty:
        suggestions = _relaxation_candidates(source, recommendation_request)
    return (
        _serialize_results(display_ranked, feedback),
        requested_limit,
        total_match_count,
        suggestions,
        None,
        results_note,
    )


@app.route("/")
def browse():
    return render_template("browse.html", recommendation_url=url_for("home"))


@app.route("/recommendation")
def home():
    state = _get_state()
    form_values = state["form_values"] if state else _build_form_values()
    return render_template(
        "index.html",
        form_values=form_values,
        priority_fields=_ordered_ranked_fields(PRIORITY_FIELDS, form_values, "priority_"),
        amenity_fields=_ordered_ranked_fields(AMENITY_FIELDS, form_values, "amenity_priority_"),
        chat_history=_get_chat_history(),
    )


@app.route("/api/listings")
def api_listings():
    try:
        listings = _serialize_browse_listings(_load_browse_listing_frame())
        return jsonify(
            {
                "status": "ok",
                "count": len(listings),
                "listings": listings,
            }
        )
    except Exception as exc:
        return jsonify({"status": "error", "message": str(exc)}), 500


@app.route("/api/property-amenities")
def api_property_amenities():
    property_id = _as_int(request.args.get("property_id"))
    if property_id is None:
        return jsonify({"status": "error", "message": "property_id is required"}), 400

    try:
        amenities = _load_property_amenities(property_id)
        return jsonify(
            {
                "status": "ok",
                "property_id": property_id,
                "count": len(amenities),
                "amenities": amenities,
            }
        )
    except Exception as exc:
        return jsonify({"status": "error", "message": str(exc)}), 500


@app.route("/recommend", methods=["POST"])
def recommend():
    form_values = _build_form_values(request.form)
    payload = _build_request_payload(form_values)

    state = {
        "form_values": form_values,
        "payload": payload,
        "feedback": _empty_feedback(),
    }
    _save_state(state)
    return redirect(url_for("results"))


@app.route("/results")
def results():
    filtered_type = request.args.get("filter")

    state = _get_state()
    if not state:
        return redirect(url_for("home"))

    try:
        results_data, requested_limit, total_match_count, suggestions, error_message, results_note = _run_recommendations(state, skip_filter = filtered_type is not None)
    except Exception as exc:
        results_data = []
        requested_limit = _as_int(state["form_values"].get("limit"), 10) or 10
        total_match_count = 0
        suggestions = []
        error_message = str(exc)
        results_note = None

    if filtered_type in ["love", "like", "hate"]: 
            filtered_data = []
            for r in results_data:
                if r.get("user_reaction") == filtered_type:
                    filtered_data.append(r)
            results_data = filtered_data

    return render_template(
        "results.html",
        form_values=state["form_values"],
        results=results_data,
        result_count=len(results_data),
        total_match_count=total_match_count,
        requested_limit=requested_limit,
        feedback_summary=_feedback_summary(state.get("feedback", _empty_feedback())),
        suggestions=suggestions,
        error_message=error_message,
        results_note=results_note,
    )


@app.route("/feedback", methods=["POST"])
def feedback():
    state = _get_state()
    if not state:
        return redirect(url_for("home"))

    _update_feedback(state, request.form.get("listing_id"), request.form.get("reaction"))
    _save_state(state)
    return redirect(url_for("results"))


@app.route("/reset-feedback", methods=["POST"])
def reset_feedback():
    state = _get_state()
    if state:
        state["feedback"] = _empty_feedback()
        _save_state(state)
    return redirect(url_for("results"))


@app.route("/api/chat", methods=["POST"])
def api_chat():
    payload = request.get_json(silent=True) or {}
    user_message = (payload.get("message") or "").strip()
    if not user_message:
        return jsonify({"status": "error", "message": "message is required"}), 400

    chat_state = _get_chat_state()
    chat_history = _get_chat_history()
    chat_history.append({"role": "user", "content": user_message})

    try:
        response = handle_chat_message(user_message, chat_state, get_engine())
        _save_chat_state(chat_state)

        assistant_message = response.get("message") or "I updated your search."
        chat_entry = {
            "role": "assistant",
            "content": assistant_message,
            "type": response.get("type"),
        }

        if response.get("type") == "recommendation":
            results_url = _sync_recommendation_state_from_chat(chat_state)
            if results_url:
                chat_entry["results_url"] = results_url
                chat_entry["results_count"] = len(response.get("listings") or [])

        chat_history.append(chat_entry)
        _save_chat_history(chat_history)

        return jsonify(
            {
                "status": "ok",
                "reply": chat_entry,
                "history": chat_history,
            }
        )
    except Exception as exc:
        return jsonify({"status": "error", "message": str(exc)}), 500


@app.route("/api/chat/reset", methods=["POST"])
def api_chat_reset():
    session.pop(CHAT_STATE_SESSION_KEY, None)
    session[CHAT_HISTORY_SESSION_KEY] = _empty_chat_history()
    session.modified = True
    return jsonify({"status": "ok", "history": _get_chat_history()})


@app.route("/health/db")
def health_db():
    try:
        check_database_connection()
        safe_url = make_url(DATABASE_URL).render_as_string(hide_password=True)
        return jsonify({"status": "ok", "database_url": safe_url})
    except Exception as exc:
        return jsonify({"status": "error", "message": str(exc)}), 500


if __name__ == "__main__":
    app.run(debug=True)
