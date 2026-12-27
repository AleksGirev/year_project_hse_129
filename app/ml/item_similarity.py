from __future__ import annotations

import numpy as np
import scipy.sparse as sp


def fit_item_knn(gram_mat: np.ndarray, k: int, shrink: float) -> np.ndarray:
    norms = np.sqrt(np.diag(gram_mat))
    sim = np.asarray(gram_mat / (np.outer(norms, norms) + shrink), dtype=np.float32)
    np.fill_diagonal(sim, 0)
    drop = np.argpartition(-sim, k, axis=0)[k:]
    np.put_along_axis(sim, drop, 0, axis=0)
    return sim


def cosine_matrix(gram_mat: np.ndarray) -> np.ndarray:
    sim = gram_mat.astype(np.float32, copy=True)
    norms = np.sqrt(np.diag(sim))
    sim /= norms[:, None]
    sim /= norms[None, :]
    return sim


def top_k_neighbors(sim: np.ndarray, k: int) -> tuple[np.ndarray, np.ndarray]:
    work = sim.copy()
    np.fill_diagonal(work, 0)
    take = min(k, work.shape[0] - 1)
    idx = np.argpartition(-work, take, axis=0)[:take]
    vals = np.take_along_axis(work, idx, axis=0)
    order = np.argsort(-vals, axis=0)
    idx = np.take_along_axis(idx, order, axis=0).T
    vals = np.take_along_axis(vals, order, axis=0).T
    return idx.astype(np.int32), vals.astype(np.float32)


def neighbors_to_csr(idx: np.ndarray, vals: np.ndarray, n_items: int) -> sp.csr_matrix:
    rows = np.repeat(np.arange(n_items, dtype=np.int64), idx.shape[1])
    return sp.csr_matrix(
        (vals.ravel(), (rows, idx.ravel().astype(np.int64))),
        shape=(n_items, n_items),
    )
