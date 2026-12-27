from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import scipy.sparse as sp
from scipy.sparse import load_npz, save_npz

CONFIG_FILE = "config.json"
CATALOG_FILE = "catalog.json"
ARRAYS_FILE = "arrays.npz"
EASE_FILE = "item_ease.npz"
SIM_FILE = "item_sim.npz"


@dataclass(frozen=True)
class ModelParams:
    lam: float
    decay_days: float
    beta: float
    alpha: float
    mmr_lambda: float

    def to_dict(self) -> dict[str, float]:
        return {
            "lambda": self.lam,
            "T": self.decay_days,
            "beta": self.beta,
            "alpha": self.alpha,
            "mmr_lambda": self.mmr_lambda,
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, float]) -> ModelParams:
        return cls(
            lam=float(raw["lambda"]),
            decay_days=float(raw["T"]),
            beta=float(raw["beta"]),
            alpha=float(raw["alpha"]),
            mmr_lambda=float(raw["mmr_lambda"]),
        )


@dataclass(frozen=True)
class ModelArtifacts:
    params: ModelParams
    model_version: str
    model_name: str
    dataset_version: str
    dataset_hash: str
    ref_time: float
    created_at: str
    metrics: dict[str, float] = field(default_factory=dict)
    movie_ids: np.ndarray = field(default_factory=lambda: np.empty(0, dtype=np.int64))
    titles: list[str] = field(default_factory=list)
    genres: list[list[str]] = field(default_factory=list)
    pop_all: np.ndarray = field(default_factory=lambda: np.empty(0, dtype=np.float32))
    pop_90: np.ndarray = field(default_factory=lambda: np.empty(0, dtype=np.float32))
    user_ids: np.ndarray = field(default_factory=lambda: np.empty(0, dtype=np.int64))
    likes_rows: np.ndarray = field(default_factory=lambda: np.empty(0, dtype=np.int32))
    likes_cols: np.ndarray = field(default_factory=lambda: np.empty(0, dtype=np.int32))
    likes_age: np.ndarray = field(default_factory=lambda: np.empty(0, dtype=np.float32))
    seen_rows: np.ndarray = field(default_factory=lambda: np.empty(0, dtype=np.int32))
    seen_cols: np.ndarray = field(default_factory=lambda: np.empty(0, dtype=np.int32))
    ease: sp.csr_matrix = field(default_factory=lambda: sp.csr_matrix((0, 0)))
    item_sim: sp.csr_matrix = field(default_factory=lambda: sp.csr_matrix((0, 0)))

    @property
    def n_items(self) -> int:
        return len(self.movie_ids)

    @property
    def n_users(self) -> int:
        return len(self.user_ids)

    def genre_names(self) -> list[str]:
        collected = {genre for entry in self.genres for genre in entry}
        return sorted(collected)

    def find_item_row(self, movie_id: int) -> int | None:
        pos = np.searchsorted(self.movie_ids, movie_id)
        if pos < self.n_items and int(self.movie_ids[pos]) == movie_id:
            return int(pos)
        return None

    def find_user_row(self, user_id: int) -> int | None:
        pos = np.searchsorted(self.user_ids, user_id)
        if pos < self.n_users and int(self.user_ids[pos]) == user_id:
            return int(pos)
        return None

    def user_like_history(self, user_row: int) -> tuple[np.ndarray, np.ndarray]:
        start, end = self._row_range(self.likes_rows, user_row)
        return self.likes_cols[start:end], self.likes_age[start:end]

    def user_rated_items(self, user_row: int) -> np.ndarray:
        start, end = self._row_range(self.seen_rows, user_row)
        return self.seen_cols[start:end]

    def similar_items(self, item_row: int, k: int) -> tuple[np.ndarray, np.ndarray]:
        start = item_row
        end = item_row + 1
        rows = self.item_sim[start:end].toarray()[0]
        take = min(k, self.n_items)
        top = np.argpartition(-rows, take - 1)[:take]
        order = np.argsort(-rows[top])
        top = top[order]
        return top[rows[top] > 0], rows[top][rows[top] > 0]

    def similarity_block(self, item_rows: np.ndarray) -> np.ndarray:
        sub = self.item_sim[item_rows][:, item_rows].toarray()
        block = np.maximum(sub, sub.T)
        return np.asarray(block, dtype=np.float32)

    def item_summaries(self, item_rows: Sequence[int]) -> list[dict[str, object]]:
        result: list[dict[str, object]] = []
        for row in item_rows:
            idx = int(row)
            result.append(
                {
                    "movie_id": int(self.movie_ids[idx]),
                    "title": self.titles[idx],
                    "genres": list(self.genres[idx]),
                }
            )
        return result

    def save(self, out_dir: Path) -> None:
        out_dir.mkdir(parents=True, exist_ok=True)
        config = {
            "model_version": self.model_version,
            "model_name": self.model_name,
            "params": self.params.to_dict(),
            "dataset_version": self.dataset_version,
            "dataset_hash": self.dataset_hash,
            "ref_time": self.ref_time,
            "created_at": self.created_at,
            "metrics": self.metrics,
        }
        (out_dir / CONFIG_FILE).write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
        catalog = self.item_summaries(list(range(self.n_items)))
        (out_dir / CATALOG_FILE).write_text(
            json.dumps(catalog, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        np.savez(
            out_dir / ARRAYS_FILE,
            user_ids=self.user_ids,
            pop_all=self.pop_all,
            pop_90=self.pop_90,
            likes_rows=self.likes_rows,
            likes_cols=self.likes_cols,
            likes_age=self.likes_age,
            seen_rows=self.seen_rows,
            seen_cols=self.seen_cols,
        )
        save_npz(out_dir / EASE_FILE, self.ease)
        save_npz(out_dir / SIM_FILE, self.item_sim)

    @classmethod
    def load(cls, path: Path) -> ModelArtifacts:
        config = json.loads((path / CONFIG_FILE).read_text(encoding="utf-8"))
        catalog = json.loads((path / CATALOG_FILE).read_text(encoding="utf-8"))
        arrays = np.load(path / ARRAYS_FILE)
        return cls(
            params=ModelParams.from_dict(config["params"]),
            model_version=str(config["model_version"]),
            model_name=str(config["model_name"]),
            dataset_version=str(config["dataset_version"]),
            dataset_hash=str(config["dataset_hash"]),
            ref_time=float(config["ref_time"]),
            created_at=str(config["created_at"]),
            metrics={str(k): float(v) for k, v in dict(config["metrics"]).items()},
            movie_ids=np.array([entry["movie_id"] for entry in catalog], dtype=np.int64),
            titles=[str(entry["title"]) for entry in catalog],
            genres=[[str(g) for g in entry["genres"]] for entry in catalog],
            pop_all=arrays["pop_all"].astype(np.float32),
            pop_90=arrays["pop_90"].astype(np.float32),
            user_ids=arrays["user_ids"].astype(np.int64),
            likes_rows=arrays["likes_rows"].astype(np.int32),
            likes_cols=arrays["likes_cols"].astype(np.int32),
            likes_age=arrays["likes_age"].astype(np.float32),
            seen_rows=arrays["seen_rows"].astype(np.int32),
            seen_cols=arrays["seen_cols"].astype(np.int32),
            ease=load_npz(path / EASE_FILE).tocsr(),
            item_sim=load_npz(path / SIM_FILE).tocsr(),
        )

    @staticmethod
    def _row_range(rows: np.ndarray, row: int) -> tuple[int, int]:
        start = int(np.searchsorted(rows, row, side="left"))
        end = np.searchsorted(rows, row, side="right")
        return int(start), int(end)
