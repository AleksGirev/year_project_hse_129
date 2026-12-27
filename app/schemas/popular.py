from __future__ import annotations

from pydantic import BaseModel

from app.schemas.common import ScoredItem


class PopularResponse(BaseModel):
    genre: str | None
    items: list[ScoredItem]


class SimilarResponse(BaseModel):
    movie_id: int
    title: str
    items: list[ScoredItem]
