from __future__ import annotations

import numpy as np
import scipy.sparse as sp


def decayed_like_matrix(
    rows: np.ndarray,
    cols: np.ndarray,
    age: np.ndarray,
    shape: tuple[int, int],
    half_life: float | None,
) -> sp.csr_matrix:
    if half_life is None:
        weight = np.ones(len(rows), dtype=np.float32)
    else:
        weight = np.power(0.5, age / half_life).astype(np.float32)
    return sp.csr_matrix((weight, (rows, cols)), shape=shape)


def ease_scores(
    like_matrix: sp.spmatrix,
    item_weights: np.ndarray | sp.spmatrix,
    rows: np.ndarray,
) -> np.ndarray:
    result = like_matrix[rows] @ item_weights
    if sp.issparse(result):
        return np.asarray(result.toarray(), dtype=np.float32)
    return np.asarray(result, dtype=np.float32)


def blend_with_popularity(base: np.ndarray, pop_90: np.ndarray, beta: float) -> np.ndarray:
    denom = np.maximum(base.max(axis=1, keepdims=True), 1e-9)
    fresh = pop_90 / pop_90.max() if pop_90.max() > 0 else pop_90
    return np.asarray(base / denom + beta * fresh, dtype=np.float32)
