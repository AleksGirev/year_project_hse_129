from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import scipy.sparse as sp
from fastapi import HTTPException, status

from app.ml import popularity, rerank, user_scoring
from app.ml.model_artifacts import ModelArtifacts
from app.schemas.common import ScoredItem

CANDIDATES = 100
LIKE_RATING = 4.0


def user_history_like_matrix(artifacts: ModelArtifacts, user_row: int) -> sp.csr_matrix:
    cols, age = artifacts.user_like_history(user_row)
    rows = np.zeros(len(cols), dtype=np.int32)
    return user_scoring.decayed_like_matrix(
        rows, cols, age, (1, artifacts.n_items), artifacts.params.decay_days
    )


def liked_items_like_matrix(
    artifacts: ModelArtifacts,
    cols: np.ndarray,
) -> sp.csr_matrix:
    if len(cols) == 0:
        return sp.csr_matrix((1, artifacts.n_items), dtype=np.float32)
    rows = np.zeros(len(cols), dtype=np.int32)
    weight = np.ones(len(cols), dtype=np.float32)
    return sp.csr_matrix((weight, (rows, cols)), shape=(1, artifacts.n_items))


def score_pipeline(
    artifacts: ModelArtifacts,
    like_matrix: sp.csr_matrix,
    excluded: np.ndarray,
) -> np.ndarray:
    base = user_scoring.ease_scores(like_matrix, artifacts.ease, np.array([0], dtype=np.int64))
    blended = user_scoring.blend_with_popularity(base, artifacts.pop_90, artifacts.params.beta)
    scored = popularity.apply_popularity_penalty(blended, artifacts.pop_all, artifacts.params.alpha)
    scored[0, excluded] = -np.inf
    return scored


def rank_to_items(artifacts: ModelArtifacts, scored: np.ndarray, k: int) -> list[ScoredItem]:
    candidates = min(CANDIDATES, artifacts.n_items - 1)
    half = np.argpartition(-scored, candidates - 1, axis=1)[:, :candidates]
    vals = np.take_along_axis(scored, half, 1)
    order = np.argsort(-vals, axis=1)
    idx = np.take_along_axis(half, order, 1)
    vals = np.take_along_axis(vals, order, 1)
    finite = np.isfinite(vals[0])
    idx = idx[:, finite]
    vals = vals[:, finite]
    if idx.shape[1] == 0:
        return []
    blocks = np.stack([artifacts.similarity_block(row) for row in idx])
    chosen = rerank.rerank_with_mmr(idx, vals, blocks, artifacts.params.mmr_lambda, k)[0]
    return [
        ScoredItem(
            movie_id=int(artifacts.movie_ids[row]),
            title=artifacts.titles[row],
            genres=list(artifacts.genres[row]),
            score=float(scored[0, row]),
        )
        for row in chosen
    ]


def recommend_for_user(artifacts: ModelArtifacts, user_id: int, k: int) -> list[ScoredItem]:
    user_row = artifacts.find_user_row(user_id)
    if user_row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User {user_id} not found",
        )
    like_matrix = user_history_like_matrix(artifacts, user_row)
    excluded = artifacts.user_rated_items(user_row)
    return rank_to_items(artifacts, score_pipeline(artifacts, like_matrix, excluded), k)


def recommend_for_liked_items(
    artifacts: ModelArtifacts,
    liked_items: Sequence[tuple[int, float]],
    k: int,
) -> list[ScoredItem]:
    ratings: dict[int, float] = {}
    for movie_id, rating in liked_items:
        ratings[movie_id] = rating
    like_cols: list[int] = []
    excluded_rows: list[int] = []
    for movie_id, rating in ratings.items():
        row = artifacts.find_item_row(movie_id)
        if row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Movie {movie_id} not found",
            )
        excluded_rows.append(row)
        if rating >= LIKE_RATING:
            like_cols.append(row)
    excluded = np.array(sorted(excluded_rows), dtype=np.int64)
    like_matrix = liked_items_like_matrix(artifacts, np.array(like_cols, dtype=np.int32))
    return rank_to_items(artifacts, score_pipeline(artifacts, like_matrix, excluded), k)
