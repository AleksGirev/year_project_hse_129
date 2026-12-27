from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.schemas.common import ScoredItem


class LikedItem(BaseModel):
    movie_id: int
    rating: float = Field(ge=0.5, le=5.0)


class ForwardRequest(BaseModel):
    user_id: int | None = None
    liked_items: list[LikedItem] | None = None
    k: int = Field(default=10, ge=1, le=50)

    @model_validator(mode="after")
    def check_target(self) -> ForwardRequest:
        has_user = self.user_id is not None
        has_items = bool(self.liked_items)
        if has_user and has_items:
            raise ValueError("Provide either user_id or liked_items, not both")
        if not has_user and not has_items:
            raise ValueError("Provide user_id or liked_items")
        return self


class ForwardResponse(BaseModel):
    model_version: str
    source: Literal["existing", "new"]
    items: list[ScoredItem]
