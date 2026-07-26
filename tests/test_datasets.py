import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_list_datasets_returns_sample_metadata(client: AsyncClient) -> None:
    response = await client.get("/datasets")

    assert response.status_code == 200
    datasets = response.json()
    assert len(datasets) == 1
    assert datasets[0]["name"] == "synthetic_flight_weather_v1"
    assert datasets[0]["record_count"] == 15
    assert "JFK" in datasets[0]["airports"]
    assert datasets[0]["source"].startswith("Synthetic data")
