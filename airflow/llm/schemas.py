from __future__ import annotations

from datetime import date
from typing import Optional

from pydantic import BaseModel


class LLMHousingPreferences(BaseModel):
    max_budget: Optional[float] = None
    target_budget: Optional[float] = None
    min_bedrooms: Optional[float] = None
    party_size: Optional[int] = None
    max_distance: Optional[float] = None
    move_in_budget: Optional[float] = None
    available_by: Optional[date] = None
    desired_days_until_available: Optional[int] = None
    require_parking: bool = False
    require_laundry: bool = False
    require_furnished: bool = False
    require_pets_allowed: bool = False
    require_cats_allowed: bool = False
    require_dogs_allowed: bool = False
    vibe: Optional[str] = None
    limit: int = 10
