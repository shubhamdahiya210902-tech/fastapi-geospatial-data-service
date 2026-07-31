"""Scale a public benchmark seed dataset inside PostgreSQL.

This creates a large benchmark dataset from downloaded public BTS/IEM seed rows
without committing bulky data. The output is public-seed scaled data: useful for
database/API performance testing, but it should not be described as raw public
observations.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import time
from dataclasses import dataclass

import asyncpg


DEFAULT_DATABASE_URL = (
    "postgresql://postgres:postgres@localhost:5432/geospatial_service"
)


@dataclass
class ScaleProgress:
    target_dataset: str
    source_rows: int
    inserted_rows: int
    table_size_gb: float
    database_size_gb: float
    elapsed_seconds: float


def normalize_database_url(value: str) -> str:
    return value.replace("postgresql+asyncpg://", "postgresql://", 1)


async def relation_size_gb(connection: asyncpg.Connection) -> tuple[float, float]:
    table_size = await connection.fetchval(
        "SELECT pg_total_relation_size('flight_weather_records')"
    )
    database_size = await connection.fetchval("SELECT pg_database_size(current_database())")
    return round(table_size / (1024**3), 3), round(database_size / (1024**3), 3)


async def count_dataset_rows(connection: asyncpg.Connection, dataset_name: str) -> int:
    return await connection.fetchval(
        "SELECT COUNT(*) FROM flight_weather_records WHERE dataset_name = $1",
        dataset_name,
    )


async def insert_scaled_chunk(
    connection: asyncpg.Connection,
    source_dataset: str,
    target_dataset: str,
    multiplier_start: int,
    multiplier_count: int,
) -> int:
    base_id = await connection.fetchval(
        "SELECT COALESCE(MAX(id), 0) FROM flight_weather_records"
    )
    result = await connection.execute(
        """
        WITH source_rows AS (
            SELECT
                ROW_NUMBER() OVER (ORDER BY id) AS source_rn,
                COUNT(*) OVER () AS source_count,
                airport_code,
                observed_at,
                latitude,
                longitude,
                temperature_c,
                wind_speed_kts,
                precipitation_mm,
                delay_minutes,
                flight_count
            FROM flight_weather_records
            WHERE dataset_name = $1
        ),
        generated_rows AS (
            SELECT
                ($3::bigint + ((series.step - 1) * source_rows.source_count)
                    + source_rows.source_rn)::integer AS id,
                $2::text AS dataset_name,
                source_rows.airport_code,
                source_rows.observed_at
                    + (($4::integer + series.step - 1) * INTERVAL '31 days')
                    AS observed_at,
                source_rows.latitude,
                source_rows.longitude,
                source_rows.temperature_c
                    + (((($4::integer + series.step - 1) % 9) - 4) * 0.05)
                    AS temperature_c,
                GREATEST(
                    0,
                    source_rows.wind_speed_kts
                        + (((($4::integer + series.step - 1) % 5) - 2) * 0.1)
                ) AS wind_speed_kts,
                source_rows.precipitation_mm,
                GREATEST(
                    0,
                    source_rows.delay_minutes
                        + ((($4::integer + series.step - 1) % 7) - 3)
                )::integer AS delay_minutes,
                source_rows.flight_count
            FROM source_rows
            CROSS JOIN generate_series(1, $5::integer) AS series(step)
        )
        INSERT INTO flight_weather_records (
            id,
            dataset_name,
            airport_code,
            observed_at,
            latitude,
            longitude,
            temperature_c,
            wind_speed_kts,
            precipitation_mm,
            delay_minutes,
            flight_count
        )
        SELECT
            id,
            dataset_name,
            airport_code,
            observed_at,
            latitude,
            longitude,
            temperature_c,
            wind_speed_kts,
            precipitation_mm,
            delay_minutes,
            flight_count
        FROM generated_rows
        """,
        source_dataset,
        target_dataset,
        base_id,
        multiplier_start,
        multiplier_count,
    )
    return int(result.split()[-1])


async def scale_dataset(args: argparse.Namespace) -> ScaleProgress:
    started_at = time.perf_counter()
    connection = await asyncpg.connect(normalize_database_url(args.database_url))
    try:
        source_rows = await count_dataset_rows(connection, args.source_dataset)
        if source_rows == 0:
            raise RuntimeError(f"Source dataset has no rows: {args.source_dataset}")

        if args.replace:
            deleted = await connection.execute(
                "DELETE FROM flight_weather_records WHERE dataset_name = $1",
                args.target_dataset,
            )
            print(f"Deleted existing target rows: {deleted}")
            await connection.execute("VACUUM ANALYZE flight_weather_records")

        inserted_rows = await count_dataset_rows(connection, args.target_dataset)
        table_size_gb, database_size_gb = await relation_size_gb(connection)
        multiplier_start = inserted_rows // source_rows

        print(
            "Starting scale run: "
            f"source_rows={source_rows:,}, target_rows={inserted_rows:,}, "
            f"table_size={table_size_gb}GB, database_size={database_size_gb}GB"
        )

        while table_size_gb < args.target_table_gb:
            if multiplier_start >= args.max_multiplier:
                print("Reached max multiplier before target size.")
                break

            chunk_multiplier = min(
                args.chunk_multiplier,
                args.max_multiplier - multiplier_start,
            )
            inserted = await insert_scaled_chunk(
                connection,
                args.source_dataset,
                args.target_dataset,
                multiplier_start,
                chunk_multiplier,
            )
            multiplier_start += chunk_multiplier
            inserted_rows += inserted
            await connection.execute("ANALYZE flight_weather_records")
            table_size_gb, database_size_gb = await relation_size_gb(connection)
            elapsed = time.perf_counter() - started_at
            print(
                f"Inserted {inserted:,} rows; target rows={inserted_rows:,}; "
                f"table={table_size_gb}GB; database={database_size_gb}GB; "
                f"elapsed={elapsed:.1f}s"
            )

        return ScaleProgress(
            target_dataset=args.target_dataset,
            source_rows=source_rows,
            inserted_rows=inserted_rows,
            table_size_gb=table_size_gb,
            database_size_gb=database_size_gb,
            elapsed_seconds=round(time.perf_counter() - started_at, 1),
        )
    finally:
        await connection.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-dataset", required=True)
    parser.add_argument("--target-dataset", required=True)
    parser.add_argument("--target-table-gb", type=float, default=10.0)
    parser.add_argument("--chunk-multiplier", type=int, default=25)
    parser.add_argument("--max-multiplier", type=int, default=800)
    parser.add_argument("--replace", action="store_true")
    parser.add_argument(
        "--database-url",
        default=os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL),
    )
    args = parser.parse_args()

    progress = asyncio.run(scale_dataset(args))
    print(
        "Scale complete: "
        f"dataset={progress.target_dataset}, "
        f"rows={progress.inserted_rows:,}, "
        f"table={progress.table_size_gb}GB, "
        f"database={progress.database_size_gb}GB, "
        f"elapsed={progress.elapsed_seconds}s"
    )


if __name__ == "__main__":
    main()
