from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import require_admin
from app.db.models import Model, Prediction, User
from app.db.session import get_db
from app.schemas.common import ScoredItem
from app.schemas.history import HistoryEntry, HistoryResponse
from app.services.history import delete_predictions

router = APIRouter(tags=["history"])


@router.get("/history", response_model=HistoryResponse)
def get_history(
    user_id: int | None = Query(default=None),
    model_version: str | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> HistoryResponse:
    stmt = select(Prediction, Model.version).join(Model, Prediction.model_id == Model.id)
    if user_id is not None:
        stmt = stmt.where(Prediction.user_id == user_id)
    if model_version is not None:
        stmt = stmt.where(Model.version == model_version)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows: list[tuple[Prediction, Any]] = list(
        db.execute(stmt.order_by(Prediction.id.desc()).limit(limit).offset(offset)).all()
    )
    items = [
        HistoryEntry(
            id=prediction.id,
            model_version=version,
            user_id=prediction.user_id,
            source=prediction.source,
            k=prediction.k,
            items=[ScoredItem.model_validate(entry) for entry in prediction.items],
            created_at=prediction.created_at,
        )
        for prediction, version in rows
    ]
    return HistoryResponse(total=total or 0, limit=limit, offset=offset, items=items)


@router.delete("/history", status_code=status.HTTP_204_NO_CONTENT)
def delete_history(
    user_id: int | None = Query(default=None),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> Response:
    deleted = delete_predictions(db, user_id)
    if deleted == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No predictions to delete",
        )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
