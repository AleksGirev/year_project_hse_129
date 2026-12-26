from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import scipy.sparse as sp

MIN_LIKES = 20
LIKE_RATING = 4.0
T_VAL_QUANTILE = 0.90
T_TEST_QUANTILE = 0.95
DAY_SECONDS = 86400


@dataclass(frozen=True)
class TimeSplit:
    likes: sp.csr_matrix
    seen: sp.csr_matrix
    future: sp.csr_matrix
    items: np.ndarray
    users: np.ndarray
    rows: np.ndarray
    cols: np.ndarray
    age: np.ndarray
    seen_rows: np.ndarray
    seen_cols: np.ndarray
    ref_time: float

    @property
    def n_users(self) -> int:
        return int(self.likes.shape[0])

    @property
    def n_items(self) -> int:
        return int(self.likes.shape[1])

    @property
    def eval_users(self) -> np.ndarray:
        return np.flatnonzero(np.diff(self.future.indptr))


def load_ratings(data_dir: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    ratings = pd.read_csv(
        data_dir / "ratings.csv",
        dtype={"userId": "int32", "movieId": "int32", "rating": "float32", "timestamp": "int64"},
    )
    movies = pd.read_csv(data_dir / "movies.csv").set_index("movieId")
    return ratings, movies


def time_cutoffs(ratings: pd.DataFrame) -> tuple[float, float]:
    t_val, t_test = ratings["timestamp"].quantile([T_VAL_QUANTILE, T_TEST_QUANTILE])
    return float(t_val), float(t_test)


def split_by_time(history_all: pd.DataFrame, target: pd.DataFrame, ref_time: float) -> TimeSplit:
    history = history_all[history_all["rating"] >= LIKE_RATING]
    counts = history["movieId"].value_counts()
    items = np.sort(counts.index[counts >= MIN_LIKES].to_numpy())
    item_idx = pd.Series(np.arange(len(items)), index=items)

    history = history[history["movieId"].isin(items)]
    users = np.sort(history["userId"].unique())
    user_idx = pd.Series(np.arange(len(users)), index=users)
    target = target[
        (target["rating"] >= LIKE_RATING)
        & target["movieId"].isin(items)
        & target["userId"].isin(users)
    ]
    known = history_all[history_all["movieId"].isin(items) & history_all["userId"].isin(users)]

    shape = (len(users), len(items))

    def pairs(frame: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
        return user_idx[frame["userId"]].to_numpy(), item_idx[frame["movieId"]].to_numpy()

    def matrix(rows: np.ndarray, cols: np.ndarray) -> sp.csr_matrix:
        return sp.csr_matrix((np.ones(len(rows), dtype=np.float32), (rows, cols)), shape=shape)

    like_rows_raw, like_cols_raw = pairs(history)
    order = np.argsort(like_rows_raw, kind="stable")
    rows = like_rows_raw[order].astype(np.int32)
    cols = like_cols_raw[order].astype(np.int32)
    age = ((ref_time - history["timestamp"].to_numpy()) / DAY_SECONDS)[order].astype(np.float32)

    seen_rows_raw, seen_cols_raw = pairs(known)
    seen_order = np.argsort(seen_rows_raw, kind="stable")
    seen_rows = seen_rows_raw[seen_order].astype(np.int32)
    seen_cols = seen_cols_raw[seen_order].astype(np.int32)

    future_rows, future_cols = pairs(target)

    return TimeSplit(
        likes=matrix(rows, cols),
        seen=matrix(seen_rows, seen_cols),
        future=matrix(future_rows, future_cols),
        items=items,
        users=users,
        rows=rows,
        cols=cols,
        age=age,
        seen_rows=seen_rows,
        seen_cols=seen_cols,
        ref_time=ref_time,
    )
