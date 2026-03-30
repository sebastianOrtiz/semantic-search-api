"""
Application factory and entry point.

``create_app()`` is the single place where the FastAPI instance is configured:
middleware, routers, exception handlers, and startup events are all wired here.
This pattern makes it trivial to create isolated test instances with different
settings.
"""

import logging
import logging.config
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from src.api.router import router
from src.core.config import settings
from src.core.exceptions import (
    FileTooLargeError,
    NotFoundError,
    ProcessingError,
    UnsupportedFileTypeError,
)

_LOG_CONFIG = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "default": {
            "format": "%(asctime)s %(levelname)s %(name)s %(message)s",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "default",
        },
    },
    "root": {
        "level": "DEBUG" if settings.DEBUG else "INFO",
        "handlers": ["console"],
    },
}

logging.config.dictConfig(_LOG_CONFIG)
logger = logging.getLogger("semantic_search")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """
    Manage application startup and shutdown events.

    Startup sequence:
    1. Run PostgreSQL schema/table migrations.
    2. Connect to ChromaDB and ensure the collection exists.
    3. Warm up the embedding model (triggers model download on first run).

    Shutdown: log a clean stop message.

    Args:
        app: The FastAPI application instance.
    """
    logger.info(
        "%s v%s starting — env=%s",
        settings.APP_NAME,
        settings.APP_VERSION,
        settings.APP_ENV,
    )

    # ------------------------------------------------------------------
    # 1. PostgreSQL migrations
    # ------------------------------------------------------------------
    try:
        from sqlalchemy.ext.asyncio import create_async_engine

        from src.store.migrations import run_migrations

        engine = create_async_engine(str(settings.DATABASE_URL), echo=False)
        async with engine.begin() as conn:
            await run_migrations(conn)
        await engine.dispose()
    except Exception as exc:
        logger.warning("Could not run DB migrations (DB may be unavailable): %s", exc)

    # ------------------------------------------------------------------
    # 2. ChromaDB connection
    # ------------------------------------------------------------------
    try:
        from src.store.chromadb import chroma_store

        chroma_store.connect()
    except Exception as exc:
        logger.warning("Could not connect to ChromaDB (may be unavailable): %s", exc)

    # ------------------------------------------------------------------
    # 3. Embedding model warm-up
    # ------------------------------------------------------------------
    try:
        from src.services.embedder import create_embedder

        embedder = create_embedder(settings.EMBEDDING_MODEL)
        embedder.warmup()
    except Exception as exc:
        logger.warning(
            "Embedding model warm-up failed — model will load on first request: %s", exc
        )

    logger.info("%s is ready on port %s", settings.APP_NAME, settings.HTTP_PORT)
    yield
    logger.info("%s shutting down", settings.APP_NAME)


def create_app() -> FastAPI:
    """
    Create and configure the FastAPI application.

    Returns:
        A fully configured ``FastAPI`` instance ready to be served by Uvicorn.
    """
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description=(
            "Semantic Search API — Upload PDF/text documents, generate embeddings with "
            "a local sentence-transformers model, and search by semantic similarity "
            "via ChromaDB."
        ),
        docs_url="/docs" if settings.APP_ENV != "production" else None,
        redoc_url="/redoc" if settings.APP_ENV != "production" else None,
        openapi_url="/openapi.json" if settings.APP_ENV != "production" else None,
        lifespan=lifespan,
    )

    # ------------------------------------------------------------------
    # CORS
    # ------------------------------------------------------------------
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.ALLOWED_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ------------------------------------------------------------------
    # Domain exception handlers
    # ------------------------------------------------------------------

    @app.exception_handler(NotFoundError)
    async def not_found_handler(request: Request, exc: NotFoundError) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(FileTooLargeError)
    async def file_too_large_handler(request: Request, exc: FileTooLargeError) -> JSONResponse:
        return JSONResponse(status_code=413, content={"detail": str(exc)})

    @app.exception_handler(UnsupportedFileTypeError)
    async def unsupported_type_handler(
        request: Request, exc: UnsupportedFileTypeError
    ) -> JSONResponse:
        return JSONResponse(status_code=415, content={"detail": str(exc)})

    @app.exception_handler(ProcessingError)
    async def processing_error_handler(
        request: Request, exc: ProcessingError
    ) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    # ------------------------------------------------------------------
    # Routers
    # ------------------------------------------------------------------
    app.include_router(router)

    # ------------------------------------------------------------------
    # Health check (no auth required)
    # ------------------------------------------------------------------
    @app.get("/health", tags=["health"], summary="Health check")
    async def health() -> dict:
        """Return a simple health status used by load balancers and Docker."""
        return {"status": "ok", "version": settings.APP_VERSION}

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "src.main:app",
        host=settings.HOST,
        port=settings.HTTP_PORT,
        reload=settings.DEBUG,
        workers=settings.WORKERS,
    )
