from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Model, ModelMetric
from app.db.session import get_db
from app.schemas.common import ModelParams
from app.schemas.models import ModelMetricOut, ModelVersionOut

router = APIRouter(tags=["models"])


@router.get("/models", response_model=list[ModelVersionOut])
def list_models(db: Session = Depends(get_db)) -> list[ModelVersionOut]:
    models = list(db.scalars(select(Model).order_by(Model.created_at.desc())).all())
    if not models:
        return []
    metric_rows = db.scalars(
        select(ModelMetric)
        .where(ModelMetric.model_id.in_([model.id for model in models]))
        .order_by(ModelMetric.id)
    ).all()
    grouped: dict[int, list[ModelMetric]] = {}
    for metric in metric_rows:
        grouped.setdefault(metric.model_id, []).append(metric)
    return [
        ModelVersionOut(
            version=model.version,
            name=model.name,
            params=ModelParams.model_validate(model.params),
            dataset_version=model.dataset_version,
            is_active=model.is_active,
            created_at=model.created_at,
            metrics=[
                ModelMetricOut(split=row.split, name=row.name, value=row.value)
                for row in grouped.get(model.id, [])
            ],
        )
        for model in models
    ]
