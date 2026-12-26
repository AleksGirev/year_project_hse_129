from __future__ import annotations

import numpy as np


def popularity_counts(
    cols: np.ndarray,
    age: np.ndarray,
    n_items: int,
    days: float | None = None,
) -> np.ndarray:
    selected = cols if days is None else cols[age < days]
    return np.bincount(selected, minlength=n_items).astype(np.float32)


def apply_popularity_penalty(scores: np.ndarray, pop_all: np.ndarray, alpha: float) -> np.ndarray:
    if alpha == 0:
        return scores.copy()
    weight = (pop_all + 1.0) ** (-alpha)
    return np.asarray(np.maximum(scores, 0.0) * weight, dtype=np.float32)
