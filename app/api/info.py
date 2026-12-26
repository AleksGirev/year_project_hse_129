from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Model, ModelMetric
from app.db.session import get_db
from app.schemas.common import ModelParams
from app.schemas.models import ActiveModel, InfoResponse

router = APIRouter(tags=["info"])

SERVICE_NAME = "Movie Recommender API"
SERVICE_DESCRIPTION = "Топ-10 фильмов по истории оценок (MovieLens 32M)"


@router.get("/info", response_model=InfoResponse)
def get_info(db: Session = Depends(get_db)) -> InfoResponse:
    model = db.scalar(select(Model).where(Model.is_active.is_(True)))
    if model is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="No active model registered",
        )
    metric_rows = db.scalars(select(ModelMetric).where(ModelMetric.model_id == model.id)).all()
    active = ActiveModel(
        version=model.version,
        name=model.name,
        params=ModelParams.model_validate(model.params),
        dataset_version=model.dataset_version,
        metrics={row.name: row.value for row in metric_rows},
    )
    return InfoResponse(service=SERVICE_NAME, description=SERVICE_DESCRIPTION, active_model=active)
