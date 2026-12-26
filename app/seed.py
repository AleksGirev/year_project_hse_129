from __future__ import annotations

import json
from typing import Any

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password, verify_password
from app.db.models import Model, ModelMetric, User
from app.db.session import SessionLocal
from app.ml.model_artifacts import CONFIG_FILE, ModelParams

FALLBACK_METRICS = {
    "Recall@10": 0.105,
    "NDCG@10": 0.176,
    "Precision@10": 0.129,
    "HitRate@10": 0.6,
    "Coverage": 0.16,
}
DEFAULT_PARAMS = ModelParams(lam=500.0, decay_days=365.0, beta=0.25, alpha=0.2, mmr_lambda=0.3)
DEFAULT_VERSION = "v1"
DEFAULT_NAME = "EASE + decay + blend + penalty + MMR"
DEFAULT_DATASET_VERSION = "ml-32m"
METRIC_SPLIT = "test"


def load_config() -> dict[str, Any]:
    config_path = settings.artifacts_dir / CONFIG_FILE
    if not config_path.is_file():
        return {}
    return dict(json.loads(config_path.read_text(encoding="utf-8")))


def seed_user(db: Session, username: str, password: str, is_admin: bool) -> User:
    user = db.scalar(select(User).where(User.username == username))
    if user is None:
        user = User(username=username, password_hash=hash_password(password), is_admin=is_admin)
        db.add(user)
        return user
    if not verify_password(password, user.password_hash):
        user.password_hash = hash_password(password)
    user.is_admin = is_admin
    return user


def seed_model(db: Session, config: dict[str, Any]) -> Model:
    version = str(config.get("model_version", DEFAULT_VERSION))
    name = str(config.get("model_name", DEFAULT_NAME))
    params = dict(config.get("params") or DEFAULT_PARAMS.to_dict())
    dataset_version = str(config.get("dataset_version", DEFAULT_DATASET_VERSION))
    metrics = {
        str(key): float(value)
        for key, value in dict(config.get("metrics") or FALLBACK_METRICS).items()
    }
    model = db.scalar(select(Model).where(Model.version == version))
    if model is None:
        model = Model(
            version=version,
            name=name,
            params=params,
            dataset_version=dataset_version,
            artifact_path=str(settings.artifacts_dir),
            is_active=True,
        )
        db.add(model)
        db.flush()
    else:
        model.name = name
        model.params = params
        model.dataset_version = dataset_version
        model.artifact_path = str(settings.artifacts_dir)
        model.is_active = True
    db.execute(
        update(Model).where(Model.is_active.is_(True), Model.id != model.id).values(is_active=False)
    )
    db.execute(delete(ModelMetric).where(ModelMetric.model_id == model.id))
    for metric_name, metric_value in metrics.items():
        db.add(
            ModelMetric(model_id=model.id, split=METRIC_SPLIT, name=metric_name, value=metric_value)
        )
    return model


def main() -> None:
    db = SessionLocal()
    try:
        config = load_config()
        seed_user(db, settings.admin_username, settings.admin_password, is_admin=True)
        seed_user(db, settings.demo_username, settings.demo_password, is_admin=False)
        model = seed_model(db, config)
        metric_count = len(config.get("metrics") or FALLBACK_METRICS)
        version = model.version
        db.commit()
    finally:
        db.close()
    print(f"seeded users: {settings.admin_username} (admin), {settings.demo_username}")
    print(f"seeded model: {version} with {metric_count} metrics")


if __name__ == "__main__":
    main()
