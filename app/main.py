from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

from fastapi import FastAPI

from app.api.routes import datasets, health, records
from app.core.config import get_settings
from app.db.init_db import initialize_database


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    await initialize_database()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Public-safe FastAPI service for synthetic flight and weather "
            "records with filtering and distance queries."
        ),
        lifespan=lifespan,
    )
    app.include_router(health.router)
    app.include_router(datasets.router)
    app.include_router(records.router)
    return app


app = create_app()
