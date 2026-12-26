from __future__ import annotations

from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, Field


def iso_z(value: datetime) -> str:
    dt = value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
    return dt.isoformat(timespec="seconds").replace("+00:00", "Z")


class ModelParams(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    lam: float = Field(alias="lambda")
    T: float
    beta: float
    alpha: float
    mmr_lambda: float


class ScoredItem(BaseModel):
    movie_id: int
    title: str
    genres: list[str]
    score: float


class HealthResponse(BaseModel):
    status: str
    model_loaded: bool
    database: str
