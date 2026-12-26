from __future__ import annotations

import os

os.environ.setdefault("DEV_MODE", "true")

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pytest
import scipy.sparse as sp
from app.db.models import Base, Model, ModelMetric
from app.db.session import get_db
from app.main import app
from app.ml.model_artifacts import ModelArtifacts, ModelParams
from app.services.artifacts import load_artifacts
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

MODEL_PARAMS = {"lambda": 10.0, "T": 30.0, "beta": 0.1, "alpha": 0.1, "mmr_lambda": 0.5}


def build_model_artifacts(out_dir: Path) -> ModelArtifacts:
    movie_ids = np.array([10, 20, 30, 40, 50], dtype=np.int64)
    n_items = len(movie_ids)
    identity = np.eye(n_items, dtype=np.float32)
    full = np.ones((n_items, n_items), dtype=np.float32) - identity
    artifacts = ModelArtifacts(
        params=ModelParams.from_dict(MODEL_PARAMS),
        model_version="v1",
        model_name="test-model",
        dataset_version="ml-32m",
        dataset_hash="test",
        ref_time=0.0,
        created_at="2027-01-01T00:00:00+00:00",
        metrics={"Recall@10": 0.5},
        movie_ids=movie_ids,
        titles=["Ten", "Twenty", "Thirty", "Forty", "Fifty"],
        genres=[["Comedy"], ["Drama"], ["Comedy", "Drama"], ["Action"], ["Comedy"]],
        pop_all=np.array([5, 4, 3, 2, 1], dtype=np.float32),
        pop_90=np.array([5, 4, 3, 2, 1], dtype=np.float32),
        user_ids=np.array([1, 2], dtype=np.int64),
        likes_rows=np.array([0, 0, 1], dtype=np.int32),
        likes_cols=np.array([0, 1, 2], dtype=np.int32),
        likes_age=np.array([0.0, 30.0, 10.0], dtype=np.float32),
        seen_rows=np.array([0, 0, 1], dtype=np.int32),
        seen_cols=np.array([0, 1, 2], dtype=np.int32),
        ease=sp.csr_matrix(identity),
        item_sim=sp.csr_matrix(full),
    )
    artifacts.save(out_dir)
    return artifacts


@dataclass(frozen=True)
class TestContext:
    client: TestClient
    session_factory: sessionmaker
    artifacts_dir: Path


@pytest.fixture()
def context(tmp_path_factory: pytest.TempPathFactory) -> Iterator[TestContext]:
    artifacts_dir = tmp_path_factory.mktemp("artifacts")
    build_model_artifacts(artifacts_dir)
    load_artifacts(artifacts_dir)
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)

    def override_get_db() -> Iterator[Session]:
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.state.db_session_factory = session_factory
    db = session_factory()
    model = Model(
        version="v1",
        name="test-model",
        params=MODEL_PARAMS,
        dataset_version="ml-32m",
        artifact_path=str(artifacts_dir),
        is_active=True,
    )
    db.add(model)
    db.flush()
    db.add(ModelMetric(model_id=model.id, split="test", name="Recall@10", value=0.5))
    db.commit()
    db.close()
    yield TestContext(
        client=TestClient(app),
        session_factory=session_factory,
        artifacts_dir=artifacts_dir,
    )
    app.dependency_overrides.clear()
    engine.dispose()
