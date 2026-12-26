from __future__ import annotations

import numpy as np
from fastapi import APIRouter, HTTPException, Query, status

from app.schemas.common import ScoredItem
from app.schemas.popular import PopularResponse
from app.services.artifacts import get_artifacts

router = APIRouter(tags=["popular"])


@router.get("/popular", response_model=PopularResponse)
def get_popular(
    genre: str | None = Query(default=None),
    k: int = Query(default=10, ge=1, le=50),
) -> PopularResponse:
    artifacts = get_artifacts()
    if genre is not None and genre not in artifacts.genre_names():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown genre: {genre}",
        )
    scores = artifacts.pop_all
    if genre is None:
        candidates = np.arange(artifacts.n_items)
    else:
        mask = np.array([genre in entry for entry in artifacts.genres], dtype=bool)
        candidates = np.nonzero(mask)[0]
    top = candidates[np.argsort(-scores[candidates], kind="stable")[:k]]
    items = [
        ScoredItem(
            movie_id=int(artifacts.movie_ids[row]),
            title=artifacts.titles[row],
            genres=list(artifacts.genres[row]),
            score=float(scores[row]),
        )
        for row in top
    ]
    return PopularResponse(genre=genre, items=items)
