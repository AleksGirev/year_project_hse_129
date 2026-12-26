from __future__ import annotations

import numpy as np
import scipy.sparse as sp


def item_cooccurrence(likes: sp.spmatrix) -> np.ndarray:
    return np.asarray((likes.T @ likes).toarray(), dtype=np.float32)


def fit_ease_weights(gram_mat: np.ndarray, lam: float) -> np.ndarray:
    g = gram_mat.astype(np.float64)
    g[np.diag_indices_from(g)] += lam
    p = np.linalg.inv(g)
    b = -p / np.diag(p)
    np.fill_diagonal(b, 0)
    return b.astype(np.float32)


def keep_top_weights(weights: np.ndarray, keep: int) -> sp.csr_matrix:
    n_rows = weights.shape[0]
    top = min(keep, n_rows - 1)
    abs_w = np.abs(weights)
    chosen = np.argpartition(-abs_w, top, axis=0)[:top]
    mask = np.zeros(weights.shape, dtype=bool)
    np.put_along_axis(mask, chosen, True, axis=0)
    masked = np.where(mask, weights, 0.0).astype(np.float32)
    result = sp.csr_matrix(masked)
    result.eliminate_zeros()
    return result
