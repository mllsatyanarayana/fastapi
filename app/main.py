from contextlib import asynccontextmanager
import logging
from collections.abc import AsyncIterator

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from app.api.routes import router as incidents_router
from app.database import SessionFactory, get_engine
from app.orm_models import Base
from app.repository import IncidentRepository, IncidentRepositoryProtocol
from app.services import IncidentNotFoundError, IncidentService

logger = logging.getLogger(__name__)


def create_app(
    repository: IncidentRepositoryProtocol | None = None,
    *,
    database_engine: Engine | None = None,
) -> FastAPI:
    uses_database = repository is None or database_engine is not None
    if repository is None:
        repository = IncidentRepository(SessionFactory)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if uses_database:
            active_engine = database_engine or get_engine()
            app.state.database_engine = active_engine
            Base.metadata.create_all(bind=active_engine)
        yield

    app = FastAPI(
        title="Incident Management API",
        description="A REST API for managing operational incidents.",
        version="1.0.0",
        lifespan=lifespan,
    )
    app.state.incident_service = IncidentService(repository)
    app.state.database_engine = database_engine

    @app.exception_handler(IncidentNotFoundError)
    async def incident_not_found_handler(
        _request: Request,
        exc: IncidentNotFoundError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=404,
            content={"detail": str(exc)},
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(
        _request: Request,
        exc: Exception,
    ) -> JSONResponse:
        logger.error(
            "Unhandled request error",
            exc_info=(type(exc), exc, exc.__traceback__),
        )
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error"},
        )

    @app.get("/health", tags=["operations"], summary="Liveness check")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get(
        "/ready",
        response_model=None,
        tags=["operations"],
        summary="Readiness check",
    )
    def readiness(request: Request) -> dict[str, str] | JSONResponse:
        active_engine: Engine | None = request.app.state.database_engine
        if active_engine is None:
            return {"status": "ready"}
        try:
            with active_engine.connect() as connection:
                connection.execute(text("SELECT 1"))
        except SQLAlchemyError as exc:
            logger.warning(
                "Database readiness check failed",
                exc_info=(type(exc), exc, exc.__traceback__),
            )
            return JSONResponse(
                status_code=503,
                content={"status": "not_ready"},
            )
        return {"status": "ready"}

    app.include_router(incidents_router)
    return app


app = create_app()
