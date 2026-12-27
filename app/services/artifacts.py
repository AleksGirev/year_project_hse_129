from __future__ import annotations

from pathlib import Path

from fastapi import HTTPException, status

from app.ml.model_artifacts import ModelArtifacts

_artifacts: ModelArtifacts | None = None


def load_artifacts(path: Path) -> ModelArtifacts:
    global _artifacts
    _artifacts = ModelArtifacts.load(path)
    return _artifacts


def artifacts_loaded() -> bool:
    return _artifacts is not None


def get_artifacts() -> ModelArtifacts:
    if _artifacts is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Artifacts not loaded",
        )
    return _artifacts
