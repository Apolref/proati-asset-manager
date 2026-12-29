"""FastAPI application factory, lifespan, healthcheck, and error handlers."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from proati.api.deps import get_db
from proati.api.v1.router import api_v1_router
from proati.core.config import get_settings
from proati.core.database import init_db
from proati.core.exceptions import DomainError
from proati.core.logging import configure_logging

STATIC_DIR = Path(__file__).resolve().parent / "static"


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    configure_logging(settings.log_level)
    init_db()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_title,
        version=settings.app_version,
        description=(
            "API REST para inventário automatizado, histórico de inspeções e gestão de "
            "reservas de equipamentos de TI escolares (PROATI)."
        ),
        lifespan=lifespan,
    )

    @app.exception_handler(DomainError)
    async def domain_error_handler(_request: Request, exc: DomainError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                    "details": exc.details,
                }
            },
        )

    @app.get("/", include_in_schema=False)
    def serve_dashboard() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/api/v1/meta", tags=["Health"], summary="Metadados da instância escolar")
    def get_meta() -> dict[str, str]:
        current = get_settings()
        return {
            "app_title": current.app_title,
            "version": current.app_version,
            "school_name": current.school_name,
        }

    @app.get("/health", tags=["Health"], summary="Healthcheck da API e banco de dados")
    def healthcheck(db: Session = Depends(get_db)) -> dict[str, str]:
        db.execute(text("SELECT 1"))
        return {"status": "ok", "database": "connected"}

    app.include_router(api_v1_router)
    return app


app = create_app()
