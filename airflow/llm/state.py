from __future__ import annotations

from pydantic import BaseModel, Field

from .feedback_schema import ListingFeedback
from .schemas import LLMHousingPreferences


class ChatState(BaseModel):
    preferences: LLMHousingPreferences = Field(default_factory=LLMHousingPreferences)
    feedback: ListingFeedback = Field(default_factory=ListingFeedback)
    last_results: list[dict] = Field(default_factory=list)
    turn_count: int = 0


def merge_preferences(old: LLMHousingPreferences, new: LLMHousingPreferences) -> LLMHousingPreferences:
    data = old.model_dump()

    for key, value in new.model_dump().items():
        if value not in [None, [], ""]:
            data[key] = value

    return LLMHousingPreferences(**data)


def merge_feedback(old: ListingFeedback, new: ListingFeedback) -> ListingFeedback:
    data = old.model_dump()

    for key, value in new.model_dump().items():
        if isinstance(value, list):
            data[key] = list(set(data.get(key, []) + value))
        elif value is True:
            data[key] = True

    return ListingFeedback(**data)
