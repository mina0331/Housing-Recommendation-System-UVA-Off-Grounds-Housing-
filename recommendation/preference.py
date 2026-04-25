from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any


def _as_bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"true", "yes", "y", "1"}:
            return True
        if lowered in {"false", "no", "n", "0"}:
            return False
    return bool(value)


def _as_float(value: Any) -> float | None:
    if value in (None, ""):
        return None
    return float(value)


def _as_int(value: Any) -> int | None:
    if value in (None, ""):
        return None
    return int(value)


def _as_date(value: Any) -> date | None:
    if value in (None, ""):
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, datetime):
        return value.date()

    text = str(value).strip()
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y", "%a, %d %b %Y %H:%M:%S %Z"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Could not parse date value: {value!r}")


@dataclass(slots=True)
class HardConstraints:
    min_bedrooms: float | None = None
    party_size: int | None = None
    max_total_monthly_cost: float | None = None
    max_move_in_cost: float | None = None
    max_distance: float | None = None
    available_by: date | None = None
    require_parking: bool = False
    require_free_parking: bool = False
    require_garage_parking: bool = False
    require_street_parking: bool = False
    require_reserved_parking: bool = False
    require_covered_parking: bool = False
    require_surface_lot_parking: bool = False
    require_laundry: bool = False
    require_furnished: bool = False
    require_pets_allowed: bool = False
    require_cats_allowed: bool = False
    require_dogs_allowed: bool = False
    exclude_contact_only: bool = False
    exclude_unavailable: bool = False

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "HardConstraints":
        data = data or {}
        return cls(
            min_bedrooms=_as_float(data.get("min_bedrooms")),
            party_size=_as_int(data.get("party_size")),
            max_total_monthly_cost=_as_float(
                data.get("max_total_monthly_cost", data.get("max_budget"))
            ),
            max_move_in_cost=_as_float(data.get("max_move_in_cost")),
            max_distance=_as_float(data.get("max_distance")),
            available_by=_as_date(data.get("available_by")),
            require_parking=_as_bool(data.get("require_parking")),
            require_free_parking=_as_bool(data.get("require_free_parking")),
            require_garage_parking=_as_bool(data.get("require_garage_parking")),
            require_street_parking=_as_bool(data.get("require_street_parking")),
            require_reserved_parking=_as_bool(data.get("require_reserved_parking")),
            require_covered_parking=_as_bool(data.get("require_covered_parking")),
            require_surface_lot_parking=_as_bool(data.get("require_surface_lot_parking")),
            require_laundry=_as_bool(data.get("require_laundry")),
            require_furnished=_as_bool(data.get("require_furnished")),
            require_pets_allowed=_as_bool(data.get("require_pets_allowed")),
            require_cats_allowed=_as_bool(data.get("require_cats_allowed")),
            require_dogs_allowed=_as_bool(data.get("require_dogs_allowed")),
            exclude_contact_only=_as_bool(data.get("exclude_contact_only")),
            exclude_unavailable=_as_bool(data.get("exclude_unavailable")),
        )


@dataclass(slots=True)
class AmenityPreferences:
    parking: float = 1.0
    laundry: float = 1.0
    gym: float = 0.5
    furnished: float = 0.5
    air_conditioning: float = 0.25
    workspace: float = 0.25
    transportation: float = 0.25

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "AmenityPreferences":
        data = data or {}
        return cls(
            parking=float(data.get("parking", 1.0)),
            laundry=float(data.get("laundry", 1.0)),
            gym=float(data.get("gym", 0.5)),
            furnished=float(data.get("furnished", 0.5)),
            air_conditioning=float(data.get("air_conditioning", 0.25)),
            workspace=float(data.get("workspace", 0.25)),
            transportation=float(data.get("transportation", 0.25)),
        )

    def as_feature_weights(self) -> dict[str, float]:
        return {
            "has_parking": self.parking,
            "has_any_laundry": self.laundry,
            "has_gym": self.gym,
            "has_furnished": self.furnished,
            "has_air_conditioning": self.air_conditioning,
            "has_workspace_business": self.workspace,
            "has_transportation": self.transportation,
        }


@dataclass(slots=True)
class ComponentWeights:
    cost: float = 0.25
    distance: float = 0.20
    availability: float = 0.15
    amenities: float = 0.15
    pets: float = 0.10
    utilities: float = 0.05
    move_in: float = 0.05
    value: float = 0.05

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "ComponentWeights":
        data = data or {}
        return cls(
            cost=float(data.get("cost", 0.25)),
            distance=float(data.get("distance", 0.20)),
            availability=float(data.get("availability", 0.15)),
            amenities=float(data.get("amenities", 0.15)),
            pets=float(data.get("pets", 0.10)),
            utilities=float(data.get("utilities", 0.05)),
            move_in=float(data.get("move_in", 0.05)),
            value=float(data.get("value", 0.05)),
        )

    def normalized(self) -> dict[str, float]:
        raw = {
            "cost": max(self.cost, 0.0),
            "distance": max(self.distance, 0.0),
            "availability": max(self.availability, 0.0),
            "amenities": max(self.amenities, 0.0),
            "pets": max(self.pets, 0.0),
            "utilities": max(self.utilities, 0.0),
            "move_in": max(self.move_in, 0.0),
            "value": max(self.value, 0.0),
        }
        total = sum(raw.values())
        if total == 0:
            equal_weight = 1.0 / len(raw)
            return {name: equal_weight for name in raw}
        return {name: value / total for name, value in raw.items()}


@dataclass(slots=True)
class SoftPreferences:
    budget_target: float | None = None
    move_in_budget_target: float | None = None
    distance_target: float | None = None
    desired_days_until_available: int | None = 30
    weights: ComponentWeights = field(default_factory=ComponentWeights)
    amenities: AmenityPreferences = field(default_factory=AmenityPreferences)

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "SoftPreferences":
        data = data or {}
        return cls(
            budget_target=_as_float(data.get("budget_target", data.get("target_budget"))),
            move_in_budget_target=_as_float(data.get("move_in_budget_target")),
            distance_target=_as_float(data.get("distance_target")),
            desired_days_until_available=_as_int(data.get("desired_days_until_available", 30)),
            weights=ComponentWeights.from_dict(data.get("weights")),
            amenities=AmenityPreferences.from_dict(
                data.get("amenities", data.get("amenity_preferences"))
            ),
        )


@dataclass(slots=True)
class RecommendationRequest:
    hard: HardConstraints = field(default_factory=HardConstraints)
    soft: SoftPreferences = field(default_factory=SoftPreferences)
    limit: int = 10

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "RecommendationRequest":
        data = data or {}
        return cls(
            hard=HardConstraints.from_dict(data.get("hard")),
            soft=SoftPreferences.from_dict(data.get("soft")),
            limit=_as_int(data.get("limit")) or 10,
        )
