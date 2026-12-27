from __future__ import annotations

from pydantic import BaseModel

from app.schemas.common import CreatedAtModel, ScoredItem


class HistoryEntry(CreatedAtModel):
    id: int
    model_version: str
    user_id: int | None
    source: str
    k: int
    items: list[ScoredItem]


class HistoryResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[HistoryEntry]
