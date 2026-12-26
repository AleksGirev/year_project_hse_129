from __future__ import annotations

import time
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import get_optional_user
from app.db.models import Model, Prediction, User
from app.db.session import get_db
from app.schemas.common import ScoredItem
from app.schemas.forward import ForwardRequest, ForwardResponse
from app.services.artifacts import get_artifacts
from app.services.recommender import recommend_for_liked_items, recommend_for_user

router = APIRouter(tags=["forward"])


@router.post("/forward", response_model=ForwardResponse)
def forward(
    payload: ForwardRequest,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> ForwardResponse:
    artifacts = get_artifacts()
    started = time.perf_counter()
    source: Literal["existing", "new"]
    items: list[ScoredItem]
    if payload.user_id is not None:
        items = recommend_for_user(artifacts, payload.user_id, payload.k)
        source = "existing"
        user_id: int | None = payload.user_id
    else:
        liked = [(entry.movie_id, entry.rating) for entry in payload.liked_items or []]
        items = recommend_for_liked_items(artifacts, liked, payload.k)
        source = "new"
        user_id = None
    duration_ms = (time.perf_counter() - started) * 1000.0
    model_row = db.scalar(select(Model).where(Model.version == artifacts.model_version))
    if model_row is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Model {artifacts.model_version} is not registered in database",
        )
    db.add(
        Prediction(
            model_id=model_row.id,
            user_id=user_id,
            source=source,
            k=payload.k,
            items=[item.model_dump() for item in items],
            duration_ms=duration_ms,
            requested_by=user.id if user is not None else None,
        )
    )
    db.commit()
    return ForwardResponse(model_version=artifacts.model_version, source=source, items=items)
