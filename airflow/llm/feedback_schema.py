from __future__ import annotations

from pydantic import BaseModel, Field


class ListingFeedback(BaseModel):
    cheaper: bool = False
    closer: bool = False
    more_amenities: bool = False
    more_available: bool = False
    more_pet_friendly: bool = False
    liked_listing_ids: list[int] = Field(default_factory=list)
    disliked_listing_ids: list[int] = Field(default_factory=list)

    def to_ranker_feedback(self) -> dict[str, list[int]]:
        return {
            "love": [],
            "like": sorted(set(self.liked_listing_ids)),
            "hate": sorted(set(self.disliked_listing_ids)),
        }
