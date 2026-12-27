from __future__ import annotations

import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request, Response
from fastapi.openapi.utils import get_openapi
from sqlalchemy.exc import SQLAlchemyError
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

from app.api.auth import router as auth_router
from app.api.forward import router as forward_router
from app.api.health import router as health_router
from app.api.history import router as history_router
from app.api.info import router as info_router
from app.api.models import router as models_router
from app.api.movies import router as movies_router
from app.api.popular import router as popular_router
from app.api.stats import router as stats_router
from app.core.config import settings
from app.core.security import oauth2_scheme
from app.db.models import ApiCall
from app.db.session import SessionLocal
from app.services.artifacts import load_artifacts


class ApiCallMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        started = time.perf_counter()
        status_code = 500
        try:
            response = await call_next(request)
            status_code = response.status_code
            return response
        finally:
            self._record(request, status_code, (time.perf_counter() - started) * 1000.0)

    def _record(self, request: Request, status_code: int, duration_ms: float) -> None:
        route = request.scope.get("route")
        template = getattr(route, "path", None) or request.url.path
        session_factory = request.app.state.db_session_factory
        db = session_factory()
        try:
            db.add(
                ApiCall(
                    route=template,
                    method=request.method,
                    status_code=status_code,
                    duration_ms=duration_ms,
                )
            )
            db.commit()
        except SQLAlchemyError:
            db.rollback()
        finally:
            db.close()


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    load_artifacts(settings.artifacts_dir)
    yield


class RecommenderApi(FastAPI):
    def openapi(self) -> dict[str, Any]:
        if self.openapi_schema is not None:
            return self.openapi_schema
        schema = get_openapi(title=self.title, version=self.version, routes=self.routes)
        schemes = schema.setdefault("components", {}).setdefault("securitySchemes", {})
        schemes.setdefault(
            oauth2_scheme.scheme_name,
            {
                "type": "oauth2",
                "flows": {"password": {"tokenUrl": "auth/token", "scopes": {}}},
            },
        )
        self.openapi_schema = schema
        return schema


def create_app() -> FastAPI:
    application = RecommenderApi(
        title="Movie Recommender API",
        version="0.1.0",
        lifespan=lifespan,
    )
    application.state.db_session_factory = SessionLocal
    application.add_middleware(ApiCallMiddleware)
    application.include_router(auth_router)
    application.include_router(info_router)
    application.include_router(health_router)
    application.include_router(models_router)
    application.include_router(popular_router)
    application.include_router(movies_router)
    application.include_router(forward_router)
    application.include_router(history_router)
    application.include_router(stats_router)
    return application


app = create_app()
