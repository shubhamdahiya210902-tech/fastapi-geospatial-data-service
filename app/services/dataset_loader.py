import csv
from pathlib import Path

from app.schemas.flight_weather import FlightWeatherRecordCreate


DATASET_NAME = "synthetic_flight_weather_v1"
DATASET_TITLE = "Synthetic Flight and Weather Sample"
DATASET_DESCRIPTION = (
    "Small public-safe dataset for demonstrating REST filtering, validation, "
    "database access, and distance queries."
)
DATASET_SOURCE = "Synthetic data generated for this public portfolio project."


def load_sample_records(path: Path) -> list[FlightWeatherRecordCreate]:
    with path.open(newline="", encoding="utf-8") as csv_file:
        reader = csv.DictReader(csv_file)
        return [FlightWeatherRecordCreate.model_validate(row) for row in reader]
