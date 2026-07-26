import pytest
from httpx import AsyncClient
from pydantic import ValidationError

from app.schemas.flight_weather import FlightWeatherRecordCreate
from app.services.distance import haversine_distance_km


@pytest.mark.asyncio
async def test_airport_code_query_validation(client: AsyncClient) -> None:
    response = await client.get("/records", params={"airport_code": "too-long-code"})

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_nearby_latitude_validation(client: AsyncClient) -> None:
    response = await client.get(
        "/records/nearby",
        params={
            "latitude": 120,
            "longitude": -73.7781,
        },
    )

    assert response.status_code == 422


def test_schema_rejects_invalid_coordinates() -> None:
    with pytest.raises(ValidationError):
        FlightWeatherRecordCreate(
            airport_code="JFK",
            observed_at="2026-01-15T08:00:00+00:00",
            latitude=91,
            longitude=-73.7781,
            temperature_c=2.1,
            wind_speed_kts=14,
            precipitation_mm=0,
            delay_minutes=18,
            flight_count=112,
        )


def test_haversine_distance_for_same_point_is_zero() -> None:
    assert haversine_distance_km(40.6413, -73.7781, 40.6413, -73.7781) == 0
