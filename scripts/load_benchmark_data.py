"""Load a processed benchmark CSV into PostgreSQL."""

from __future__ import annotations

import argparse
import asyncio
import csv
import os
from datetime import datetime
from pathlib import Path

import asyncpg


DEFAULT_DATABASE_URL = (
    "postgresql://postgres:postgres@localhost:5432/geospatial_service"
)


def normalize_database_url(value: str) -> str:
    return value.replace("postgresql+asyncpg://", "postgresql://", 1)


def parse_record(
    row: dict[str, str],
    record_id: int,
    dataset_name: str,
) -> tuple[object, ...]:
    return (
        record_id,
        dataset_name,
        row["airport_code"].strip().upper(),
        datetime.fromisoformat(row["observed_at"]),
        float(row["latitude"]),
        float(row["longitude"]),
        float(row["temperature_c"]),
        float(row["wind_speed_kts"]),
        float(row["precipitation_mm"]),
        int(row["delay_minutes"]),
        int(row["flight_count"]),
    )


async def load_csv(
    csv_path: Path,
    dataset_name: str,
    database_url: str,
    replace: bool,
    batch_size: int,
) -> int:
    connection = await asyncpg.connect(normalize_database_url(database_url))
    try:
        if replace:
            deleted = await connection.execute(
                "DELETE FROM flight_weather_records WHERE dataset_name = $1",
                dataset_name,
            )
            print(f"Deleted existing rows for {dataset_name}: {deleted}")

        next_id = await connection.fetchval(
            "SELECT COALESCE(MAX(id), 0) + 1 FROM flight_weather_records"
        )

        inserted = 0
        batch: list[tuple[object, ...]] = []
        with csv_path.open(newline="", encoding="utf-8") as csv_file:
            reader = csv.DictReader(csv_file)
            for row in reader:
                batch.append(parse_record(row, next_id + inserted, dataset_name))
                inserted += 1
                if len(batch) >= batch_size:
                    await connection.copy_records_to_table(
                        "flight_weather_records",
                        records=batch,
                        columns=[
                            "id",
                            "dataset_name",
                            "airport_code",
                            "observed_at",
                            "latitude",
                            "longitude",
                            "temperature_c",
                            "wind_speed_kts",
                            "precipitation_mm",
                            "delay_minutes",
                            "flight_count",
                        ],
                    )
                    print(f"Inserted {inserted:,} rows...")
                    batch.clear()

        if batch:
            await connection.copy_records_to_table(
                "flight_weather_records",
                records=batch,
                columns=[
                    "id",
                    "dataset_name",
                    "airport_code",
                    "observed_at",
                    "latitude",
                    "longitude",
                    "temperature_c",
                    "wind_speed_kts",
                    "precipitation_mm",
                    "delay_minutes",
                    "flight_count",
                ],
            )

        await connection.execute("ANALYZE flight_weather_records")
        return inserted
    finally:
        await connection.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", required=True, type=Path)
    parser.add_argument("--dataset-name", required=True)
    parser.add_argument(
        "--database-url",
        default=os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL),
    )
    parser.add_argument("--replace", action="store_true")
    parser.add_argument("--batch-size", type=int, default=10_000)
    args = parser.parse_args()

    inserted = asyncio.run(
        load_csv(
            args.csv,
            args.dataset_name,
            args.database_url,
            args.replace,
            args.batch_size,
        )
    )
    print(f"Loaded {inserted:,} rows for dataset {args.dataset_name}")


if __name__ == "__main__":
    main()
