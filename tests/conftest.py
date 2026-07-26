from collections.abc import AsyncGenerator

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import get_settings
from app.db.init_db import create_database_schema, seed_database
from app.db.session import dispose_engine, get_sessionmaker


@pytest.fixture
async def client(tmp_path, monkeypatch) -> AsyncGenerator[AsyncClient, None]:
    database_path = tmp_path / "test_geospatial_service.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{database_path.as_posix()}")
    monkeypatch.setenv("CREATE_TABLES_ON_STARTUP", "false")
    monkeypatch.setenv("SEED_DATABASE_ON_STARTUP", "false")
    get_settings.cache_clear()
    await dispose_engine()

    await create_database_schema()
    async_session = get_sessionmaker()
    async with async_session() as session:
        await seed_database(session, get_settings().sample_dataset_path)

    from app.main import create_app

    test_app = create_app()
    transport = ASGITransport(app=test_app)
    async with AsyncClient(transport=transport, base_url="http://test") as async_client:
        yield async_client

    await dispose_engine()
    get_settings.cache_clear()
