from __future__ import annotations

from typing import Any

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi

from app.api.auth import router as auth_router
from app.core.security import oauth2_scheme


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
    application = RecommenderApi(title="Movie Recommender API", version="0.1.0")
    application.include_router(auth_router)
    return application


app = create_app()
