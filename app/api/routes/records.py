from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import Select, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_session
from app.models import FlightWeatherRecord
from app.schemas.flight_weather import (
    FlightWeatherRecordRead,
    NearbyFlightWeatherRecord,
)
from app.services.distance import haversine_distance_km


router = APIRouter(prefix="/records", tags=["records"])
SessionDep = Annotated[AsyncSession, Depends(get_session)]


def _apply_record_filters(
    statement: Select[tuple[FlightWeatherRecord]],
    airport_code: str | None,
    start_at: datetime | None,
    end_at: datetime | None,
) -> Select[tuple[FlightWeatherRecord]]:
    if airport_code:
        statement = statement.where(
            FlightWeatherRecord.airport_code == airport_code.strip().upper()
        )
    if start_at:
        statement = statement.where(FlightWeatherRecord.observed_at >= start_at)
    if end_at:
        statement = statement.where(FlightWeatherRecord.observed_at <= end_at)
    return statement


@router.get("", response_model=list[FlightWeatherRecordRead])
async def list_records(
    session: SessionDep,
    airport_code: Annotated[
        str | None,
        Query(min_length=3, max_length=8, pattern=r"^[A-Za-z0-9]+$"),
    ] = None,
    start_at: datetime | None = None,
    end_at: datetime | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[FlightWeatherRecord]:
    statement = select(FlightWeatherRecord).order_by(
        FlightWeatherRecord.observed_at,
        FlightWeatherRecord.airport_code,
    )
    statement = _apply_record_filters(statement, airport_code, start_at, end_at)
    statement = statement.limit(limit).offset(offset)
    return list((await session.scalars(statement)).all())


@router.get("/search", response_model=list[FlightWeatherRecordRead])
async def search_records(
    session: SessionDep,
    airport_code: Annotated[
        str | None,
        Query(min_length=3, max_length=8, pattern=r"^[A-Za-z0-9]+$"),
    ] = None,
    start_at: datetime | None = None,
    end_at: datetime | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
) -> list[FlightWeatherRecord]:
    statement = select(FlightWeatherRecord).order_by(
        FlightWeatherRecord.observed_at,
        FlightWeatherRecord.airport_code,
    )
    statement = _apply_record_filters(statement, airport_code, start_at, end_at)
    statement = statement.limit(limit)
    return list((await session.scalars(statement)).all())


@router.get("/nearby", response_model=list[NearbyFlightWeatherRecord])
async def find_nearby_records(
    session: SessionDep,
    latitude: Annotated[float, Query(ge=-90, le=90)],
    longitude: Annotated[float, Query(ge=-180, le=180)],
    radius_km: Annotated[float, Query(gt=0, le=5000)] = 100,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
) -> list[NearbyFlightWeatherRecord]:
    records = (await session.scalars(select(FlightWeatherRecord))).all()

    nearby_records: list[NearbyFlightWeatherRecord] = []
    for record in records:
        distance_km = haversine_distance_km(
            latitude,
            longitude,
            record.latitude,
            record.longitude,
        )
        if distance_km <= radius_km:
            record_payload = FlightWeatherRecordRead.model_validate(
                record,
                from_attributes=True,
            ).model_dump()
            nearby_records.append(
                NearbyFlightWeatherRecord(
                    **record_payload,
                    distance_km=round(distance_km, 2),
                )
            )

    return sorted(nearby_records, key=lambda record: record.distance_km)[:limit]


@router.get("/{record_id}", response_model=FlightWeatherRecordRead)
async def get_record(record_id: int, session: SessionDep) -> FlightWeatherRecord:
    record = await session.get(FlightWeatherRecord, record_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Record not found")
    return record
