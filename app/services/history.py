from __future__ import annotations

from typing import Any, cast

from sqlalchemy import delete
from sqlalchemy.engine import CursorResult
from sqlalchemy.orm import Session

from app.db.models import Prediction


def delete_predictions(db: Session, user_id: int | None) -> int:
    stmt = delete(Prediction)
    if user_id is not None:
        stmt = stmt.where(Prediction.user_id == user_id)
    result = cast(CursorResult[Any], db.execute(stmt))
    db.commit()
    return result.rowcount
