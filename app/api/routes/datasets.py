from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import distinct, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_session
from app.models import FlightWeatherRecord
from app.schemas.dataset import DatasetMetadata
from app.services.dataset_loader import (
    DATASET_DESCRIPTION,
    DATASET_NAME,
    DATASET_SOURCE,
    DATASET_TITLE,
)


router = APIRouter(prefix="/datasets", tags=["datasets"])
SessionDep = Annotated[AsyncSession, Depends(get_session)]


@router.get("", response_model=list[DatasetMetadata])
async def list_datasets(session: SessionDep) -> list[DatasetMetadata]:
    summary = (
        await session.execute(
            select(
                func.count(FlightWeatherRecord.id),
                func.min(FlightWeatherRecord.observed_at),
                func.max(FlightWeatherRecord.observed_at),
            ).where(FlightWeatherRecord.dataset_name == DATASET_NAME)
        )
    ).one()

    airports = (
        await session.scalars(
            select(distinct(FlightWeatherRecord.airport_code))
            .where(FlightWeatherRecord.dataset_name == DATASET_NAME)
            .order_by(FlightWeatherRecord.airport_code)
        )
    ).all()

    return [
        DatasetMetadata(
            name=DATASET_NAME,
            title=DATASET_TITLE,
            description=DATASET_DESCRIPTION,
            source=DATASET_SOURCE,
            record_count=summary[0],
            airports=list(airports),
            first_observed_at=summary[1],
            last_observed_at=summary[2],
        )
    ]
