from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import shutil
import ssl
import urllib.request
import zipfile
from datetime import UTC, datetime
from pathlib import Path

import certifi
import numpy as np
import pandas as pd
import scipy.sparse as sp

from app.ml import ease_model, item_similarity, popularity, rerank, time_split, user_scoring
from app.ml.model_artifacts import ModelArtifacts, ModelParams

MODEL_NAME = "EASE + decay + blend + penalty + MMR"
DATASET_VERSION = "ml-32m"
DOWNLOAD_URL = "https://files.grouplens.org/datasets/movielens/ml-32m.zip"
DEFAULT_PARAMS = ModelParams(lam=500.0, decay_days=365.0, beta=0.25, alpha=0.2, mmr_lambda=0.3)
TOP_K = 10
CANDIDATES = 100
B_TOP = 1000
NEIGHBOR_TOP = 1000
BATCH = 512
POP_FRESH_DAYS = 90.0


def ensure_dataset_downloaded(data_dir: Path) -> Path:
    for candidate in (data_dir, Path("ml-32m"), Path("../ml-32m")):
        if (candidate / "ratings.csv").exists():
            return candidate
    data_dir.parent.mkdir(parents=True, exist_ok=True)
    archive = data_dir.parent / "ml-32m.zip"
    context = ssl.create_default_context(cafile=certifi.where())
    request = urllib.request.Request(DOWNLOAD_URL)
    with (
        urllib.request.urlopen(request, context=context) as response,
        archive.open("wb") as handle,
    ):
        shutil.copyfileobj(response, handle)
    with zipfile.ZipFile(archive) as opened:
        opened.extractall(data_dir.parent)
    archive.unlink()
    return data_dir


def dataset_checksum(data_dir: Path) -> str:
    digest = hashlib.md5()
    with (data_dir / "ratings.csv").open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_artifacts(
    params: ModelParams,
    data: time_split.TimeSplit,
    movies: pd.DataFrame,
    version: str,
    checksum: str,
) -> ModelArtifacts:
    pop_all = popularity.popularity_counts(data.cols, data.age, data.n_items)
    pop_90 = popularity.popularity_counts(data.cols, data.age, data.n_items, days=POP_FRESH_DAYS)
    history_matrix = user_scoring.decayed_like_matrix(
        data.rows, data.cols, data.age, (data.n_users, data.n_items), params.decay_days
    )
    gram_hist = ease_model.item_cooccurrence(history_matrix)
    weights = ease_model.fit_ease_weights(gram_hist, params.lam)
    del gram_hist
    ease_sparse = ease_model.keep_top_weights(weights, B_TOP)
    del weights
    sim = item_similarity.cosine_matrix(ease_model.item_cooccurrence(data.likes))
    idx, vals = item_similarity.top_k_neighbors(sim, NEIGHBOR_TOP)
    del sim
    item_sim = item_similarity.neighbors_to_csr(idx, vals, data.n_items)
    titles = [str(value) for value in movies.loc[data.items, "title"].tolist()]
    raw_genres = movies.loc[data.items, "genres"].tolist()
    genres = [[str(g) for g in str(value).split("|")] for value in raw_genres]
    return ModelArtifacts(
        params=params,
        model_version=version,
        model_name=MODEL_NAME,
        dataset_version=DATASET_VERSION,
        dataset_hash=checksum,
        ref_time=data.ref_time,
        created_at=datetime.now(UTC).isoformat(),
        metrics={},
        movie_ids=data.items.astype(np.int64),
        titles=titles,
        genres=genres,
        pop_all=pop_all,
        pop_90=pop_90,
        user_ids=data.users.astype(np.int64),
        likes_rows=data.rows,
        likes_cols=data.cols,
        likes_age=data.age,
        seen_rows=data.seen_rows,
        seen_cols=data.seen_cols,
        ease=ease_sparse,
        item_sim=item_sim,
    )


def recommendation_metrics(top: np.ndarray, future: sp.spmatrix, n_items: int) -> dict[str, float]:
    k = top.shape[1]
    hits = np.zeros(top.shape, dtype=bool)
    for i in range(len(top)):
        start, end = future.indptr[i], future.indptr[i + 1]
        hits[i] = np.isin(top[i], future.indices[start:end])
    n_rel = np.diff(future.indptr).astype(np.int64)
    disc = 1.0 / np.log2(np.arange(2, k + 2))
    idcg = np.cumsum(disc)[np.minimum(n_rel, k) - 1]
    return {
        "Recall@10": float((hits.sum(1) / n_rel).mean()),
        "NDCG@10": float(((hits * disc).sum(1) / idcg).mean()),
        "Precision@10": float(hits.mean()),
        "HitRate@10": float((hits.sum(1) > 0).mean()),
        "Coverage": float(len(np.unique(top)) / n_items),
    }


def evaluate_on_test(art: ModelArtifacts, data: time_split.TimeSplit) -> dict[str, float]:
    params = art.params
    history_matrix = user_scoring.decayed_like_matrix(
        art.likes_rows, art.likes_cols, art.likes_age, (art.n_users, art.n_items), params.decay_days
    )
    eval_users = data.eval_users
    collected: list[np.ndarray] = []
    for start in range(0, len(eval_users), BATCH):
        rows = eval_users[start : start + BATCH]
        base = user_scoring.ease_scores(history_matrix, art.ease, rows)
        blended = user_scoring.blend_with_popularity(base, art.pop_90, params.beta)
        scored = popularity.apply_popularity_penalty(blended, art.pop_all, params.alpha)
        scored[data.seen[rows].nonzero()] = -np.inf
        half = np.argpartition(-scored, CANDIDATES, axis=1)[:, :CANDIDATES]
        vals = np.take_along_axis(scored, half, 1)
        order = np.argsort(-vals, axis=1)
        idx = np.take_along_axis(half, order, 1)
        vals = np.take_along_axis(vals, order, 1)
        blocks = np.stack([art.similarity_block(row) for row in idx])
        collected.append(rerank.rerank_with_mmr(idx, vals, blocks, params.mmr_lambda, TOP_K))
    top = np.vstack(collected)
    return recommendation_metrics(top, data.future[eval_users], art.n_items)


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.ml.train")
    parser.add_argument("--data-dir", type=Path, default=Path("data/ml-32m"))
    parser.add_argument("--out-dir", type=Path, default=Path("data/artifacts"))
    parser.add_argument("--version", default="v1")
    parser.add_argument("--eval", action="store_true")
    args = parser.parse_args()

    data_dir = ensure_dataset_downloaded(args.data_dir)
    ratings, movies = time_split.load_ratings(data_dir)
    _, t_test = time_split.time_cutoffs(ratings)
    data = time_split.split_by_time(
        ratings[ratings["timestamp"] < t_test],
        ratings[ratings["timestamp"] >= t_test],
        t_test,
    )
    del ratings

    art = build_artifacts(DEFAULT_PARAMS, data, movies, args.version, dataset_checksum(data_dir))
    if args.eval:
        art = dataclasses.replace(art, metrics=evaluate_on_test(art, data))
    art.save(args.out_dir)
    print(f"items={art.n_items} users={art.n_users}")
    print(json.dumps(art.metrics, indent=2))
    print(f"artifacts -> {args.out_dir}")


if __name__ == "__main__":
    main()
