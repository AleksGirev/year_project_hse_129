from __future__ import annotations

import numpy as np


def rerank_with_mmr(
    candidate_idx: np.ndarray,
    candidate_val: np.ndarray,
    sim_blocks: np.ndarray,
    lam: float,
    k: int,
) -> np.ndarray:
    take = min(k, candidate_idx.shape[1])
    spread = np.maximum(candidate_val[:, :1] - candidate_val[:, -1:], 1e-9)
    rel = (candidate_val - candidate_val[:, -1:]) / spread
    batch = np.arange(len(candidate_idx))
    max_sim = np.zeros(rel.shape, dtype=np.float32)
    taken = np.zeros(rel.shape, dtype=bool)
    chosen = np.empty((len(candidate_idx), take), dtype=np.int64)
    for step in range(take):
        gain = lam * rel - (1.0 - lam) * max_sim
        gain[taken] = -np.inf
        pick = gain.argmax(axis=1)
        chosen[:, step] = pick
        taken[batch, pick] = True
        max_sim = np.maximum(max_sim, sim_blocks[batch, pick, :])
    return np.take_along_axis(candidate_idx, chosen, 1)
