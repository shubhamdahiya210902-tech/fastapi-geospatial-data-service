import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_list_records_returns_seeded_records(client: AsyncClient) -> None:
    response = await client.get("/records")

    assert response.status_code == 200
    records = response.json()
    assert len(records) == 15
    assert records[0]["dataset_name"] == "synthetic_flight_weather_v1"


@pytest.mark.asyncio
async def test_filter_records_by_airport_code(client: AsyncClient) -> None:
    response = await client.get("/records", params={"airport_code": "jfk"})

    assert response.status_code == 200
    records = response.json()
    assert len(records) == 2
    assert {record["airport_code"] for record in records} == {"JFK"}


@pytest.mark.asyncio
async def test_get_record_by_id(client: AsyncClient) -> None:
    list_response = await client.get("/records", params={"limit": 1})
    record_id = list_response.json()[0]["id"]

    response = await client.get(f"/records/{record_id}")

    assert response.status_code == 200
    assert response.json()["id"] == record_id


@pytest.mark.asyncio
async def test_get_record_returns_404_for_missing_id(client: AsyncClient) -> None:
    response = await client.get("/records/99999")

    assert response.status_code == 404
    assert response.json()["detail"] == "Record not found"


@pytest.mark.asyncio
async def test_nearby_records_returns_distance_sorted_results(
    client: AsyncClient,
) -> None:
    response = await client.get(
        "/records/nearby",
        params={
            "latitude": 40.6413,
            "longitude": -73.7781,
            "radius_km": 50,
        },
    )

    assert response.status_code == 200
    records = response.json()
    assert len(records) == 2
    assert records[0]["airport_code"] == "JFK"
    assert records[0]["distance_km"] == 0
    assert records == sorted(records, key=lambda record: record["distance_km"])
