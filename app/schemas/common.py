from __future__ import annotations

from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, Field, field_serializer


def iso_z(value: datetime) -> str:
    dt = value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
    return dt.isoformat(timespec="seconds").replace("+00:00", "Z")


class CreatedAtModel(BaseModel):
    created_at: datetime

    @field_serializer("created_at")
    @classmethod
    def serialize_created_at(cls, value: datetime) -> str:
        return iso_z(value)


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
