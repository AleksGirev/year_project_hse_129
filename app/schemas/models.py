from __future__ import annotations

from pydantic import BaseModel

from app.schemas.common import CreatedAtModel, ModelParams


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


class ModelVersionOut(CreatedAtModel):
    version: str
    name: str
    params: ModelParams
    dataset_version: str
    is_active: bool
    metrics: list[ModelMetricOut]
