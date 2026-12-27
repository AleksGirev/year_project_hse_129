from __future__ import annotations

from fastapi import APIRouter, HTTPException, Path, Query, status

from app.schemas.common import ScoredItem
from app.schemas.popular import SimilarResponse
from app.services.artifacts import get_artifacts

router = APIRouter(tags=["movies"])


@router.get("/movies/{movie_id}/similar", response_model=SimilarResponse)
def get_similar(
    movie_id: int = Path(...),
    k: int = Query(default=10, ge=1, le=50),
) -> SimilarResponse:
    artifacts = get_artifacts()
    row = artifacts.find_item_row(movie_id)
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Movie {movie_id} not found",
        )
    neighbor_rows, scores = artifacts.similar_items(row, k)
    items = [
        ScoredItem(
            movie_id=int(artifacts.movie_ids[neighbor]),
            title=artifacts.titles[neighbor],
            genres=list(artifacts.genres[neighbor]),
            score=float(scores[position]),
        )
        for position, neighbor in enumerate(neighbor_rows)
    ]
    return SimilarResponse(movie_id=movie_id, title=artifacts.titles[row], items=items)
