from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.session import Base, get_engine, get_sessionmaker
from app.models import FlightWeatherRecord
from app.services.dataset_loader import DATASET_NAME, load_sample_records


async def create_database_schema() -> None:
    engine = get_engine()
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)


async def seed_database(session: AsyncSession, dataset_path: Path) -> int:
    existing_count = await session.scalar(
        select(func.count()).select_from(FlightWeatherRecord)
    )
    if existing_count:
        return 0

    sample_records = load_sample_records(dataset_path)
    session.add_all(
        FlightWeatherRecord(
            dataset_name=DATASET_NAME,
            **record.model_dump(),
        )
        for record in sample_records
    )
    await session.commit()
    return len(sample_records)


async def initialize_database() -> None:
    settings = get_settings()
    if settings.create_tables_on_startup:
        await create_database_schema()

    if settings.seed_database_on_startup:
        async_session = get_sessionmaker()
        async with async_session() as session:
            await seed_database(session, settings.sample_dataset_path)
