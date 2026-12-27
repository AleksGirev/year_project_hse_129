from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field, field_serializer

from app.schemas.common import iso_z


class StatsPeriod(BaseModel):
    from_: datetime | None = Field(default=None, serialization_alias="from")
    to: datetime | None = None

    @field_serializer("from_", "to")
    @classmethod
    def serialize_period(cls, value: datetime | None) -> str | None:
        return iso_z(value) if value is not None else None


class LatencyStats(BaseModel):
    p50: float
    p90: float
    p99: float


class RouteStats(BaseModel):
    route: str
    method: str
    calls: int
    status_2xx: int
    status_4xx: int
    latency_ms: LatencyStats


class StatsResponse(BaseModel):
    period: StatsPeriod
    routes: list[RouteStats]
