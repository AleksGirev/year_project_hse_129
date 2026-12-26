from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, field_serializer

from app.schemas.common import ModelParams, iso_z


class ModelMetricOut(BaseModel):
    split: str
    name: str
    value: float


class ActiveModel(BaseModel):
    version: str
    name: str
    params: ModelParams
    dataset_version: str
    metrics: dict[str, float]


class InfoResponse(BaseModel):
    service: str
    description: str
    active_model: ActiveModel


class ModelVersionOut(BaseModel):
    version: str
    name: str
    params: ModelParams
    dataset_version: str
    is_active: bool
    created_at: datetime
    metrics: list[ModelMetricOut]

    @field_serializer("created_at")
    @classmethod
    def serialize_created_at(cls, value: datetime) -> str:
        return iso_z(value)
