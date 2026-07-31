"""Benchmark dataset-scoped airport/time-window queries in PostgreSQL."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import platform
import statistics
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import asyncpg


DEFAULT_DATABASE_URL = (
    "postgresql://postgres:postgres@localhost:5432/geospatial_service"
)
BENCHMARK_INDEX = "ix_fwr_benchmark_dataset_airport_observed_at"
AIRPORT_TIME_INDEX = "ix_fwr_benchmark_airport_observed_at"
OBSERVED_AT_INDEX = "ix_flight_weather_records_observed_at"

BENCHMARK_QUERY = """
SELECT id, airport_code, observed_at, delay_minutes, flight_count
FROM flight_weather_records
WHERE dataset_name = $1
  AND airport_code = $2
  AND observed_at BETWEEN $3 AND $4
ORDER BY observed_at, airport_code
LIMIT $5 OFFSET $6
"""


def normalize_database_url(value: str) -> str:
    return value.replace("postgresql+asyncpg://", "postgresql://", 1)


def percentile(values: list[float], rank: float) -> float:
    if not values:
        return 0.0
    sorted_values = sorted(values)
    index = int(round((len(sorted_values) - 1) * rank))
    return sorted_values[index]


def summarize(values: list[float]) -> dict[str, float]:
    return {
        "min_ms": round(min(values), 3),
        "median_ms": round(statistics.median(values), 3),
        "mean_ms": round(statistics.mean(values), 3),
        "p95_ms": round(percentile(values, 0.95), 3),
    }


async def pick_airport(connection: asyncpg.Connection, dataset_name: str) -> str:
    airport = await connection.fetchval(
        """
        SELECT airport_code
        FROM flight_weather_records
        WHERE dataset_name = $1
        GROUP BY airport_code
        ORDER BY COUNT(*) DESC
        LIMIT 1
        """,
        dataset_name,
    )
    if not airport:
        raise RuntimeError(f"No rows found for dataset {dataset_name}")
    return airport


async def dataset_bounds(
    connection: asyncpg.Connection,
    dataset_name: str,
) -> tuple[datetime, datetime, int]:
    row = await connection.fetchrow(
        """
        SELECT MIN(observed_at) AS start_at,
               MAX(observed_at) AS end_at,
               COUNT(*) AS record_count
        FROM flight_weather_records
        WHERE dataset_name = $1
        """,
        dataset_name,
    )
    if row is None or row["record_count"] == 0:
        raise RuntimeError(f"No rows found for dataset {dataset_name}")
    return row["start_at"], row["end_at"], row["record_count"]


async def set_optimized_indexes(
    connection: asyncpg.Connection,
    enabled: bool,
) -> None:
    if enabled:
        await connection.execute(f"DROP INDEX IF EXISTS {BENCHMARK_INDEX}")
        await connection.execute(f"DROP INDEX IF EXISTS {AIRPORT_TIME_INDEX}")
        await connection.execute(f"DROP INDEX IF EXISTS {OBSERVED_AT_INDEX}")
        await connection.execute(
            f"""
            CREATE INDEX {BENCHMARK_INDEX}
            ON flight_weather_records (dataset_name, airport_code, observed_at)
            """
        )
        await connection.execute(
            f"""
            CREATE INDEX {AIRPORT_TIME_INDEX}
            ON flight_weather_records (airport_code, observed_at)
            """
        )
    else:
        await connection.execute(f"DROP INDEX IF EXISTS {BENCHMARK_INDEX}")
        await connection.execute(f"DROP INDEX IF EXISTS {AIRPORT_TIME_INDEX}")
        await connection.execute(
            f"""
            CREATE INDEX IF NOT EXISTS {OBSERVED_AT_INDEX}
            ON flight_weather_records (observed_at)
            """
        )
    await connection.execute("ANALYZE flight_weather_records")


async def explain_query(
    connection: asyncpg.Connection,
    dataset_name: str,
    airport: str,
    start_at: datetime,
    end_at: datetime,
    limit: int,
    offset: int,
) -> list[str]:
    rows = await connection.fetch(
        "EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT) " + BENCHMARK_QUERY,
        dataset_name,
        airport,
        start_at,
        end_at,
        limit,
        offset,
    )
    return [row["QUERY PLAN"] for row in rows]


async def measure_query(
    connection: asyncpg.Connection,
    dataset_name: str,
    airport: str,
    start_at: datetime,
    end_at: datetime,
    limit: int,
    offset: int,
    iterations: int,
    warmups: int,
) -> tuple[list[float], int]:
    row_count = 0
    for _ in range(warmups):
        row_count = len(
            await connection.fetch(
                BENCHMARK_QUERY,
                dataset_name,
                airport,
                start_at,
                end_at,
                limit,
                offset,
            )
        )

    timings: list[float] = []
    for _ in range(iterations):
        started_at = time.perf_counter()
        rows = await connection.fetch(
            BENCHMARK_QUERY,
            dataset_name,
            airport,
            start_at,
            end_at,
            limit,
            offset,
        )
        timings.append((time.perf_counter() - started_at) * 1000)
        row_count = len(rows)
    return timings, row_count


async def collect_database_metadata(
    connection: asyncpg.Connection,
    dataset_name: str,
) -> dict[str, Any]:
    table_size_bytes = await connection.fetchval(
        "SELECT pg_total_relation_size('flight_weather_records')"
    )
    database_size_bytes = await connection.fetchval(
        "SELECT pg_database_size(current_database())"
    )
    postgres_version = await connection.fetchval("SELECT version()")
    airport_counts = await connection.fetch(
        """
        SELECT airport_code, COUNT(*) AS records
        FROM flight_weather_records
        WHERE dataset_name = $1
        GROUP BY airport_code
        ORDER BY records DESC
        """,
        dataset_name,
    )
    return {
        "table_size_mb": round(table_size_bytes / (1024 * 1024), 2),
        "database_size_mb": round(database_size_bytes / (1024 * 1024), 2),
        "postgres_version": postgres_version,
        "airport_counts": [
            {"airport_code": row["airport_code"], "records": row["records"]}
            for row in airport_counts
        ],
    }


def improvement_percent(baseline_median: float, optimized_median: float) -> float:
    if baseline_median <= 0:
        return 0.0
    return round(((baseline_median - optimized_median) / baseline_median) * 100, 2)


def write_markdown_report(path: Path, report: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    baseline = report["baseline"]["summary"]
    optimized = report["optimized"]["summary"]
    table_size_mb = report["database"]["table_size_mb"]
    if table_size_mb >= 10_240:
        benchmark_note = (
            "This is a 10GB-scale PostgreSQL benchmark derived from public "
            "BTS/IEM seed data using timestamp shifts and small numeric "
            "variations. It is valid evidence for 10GB-scale database/API "
            "performance testing, but it should not be described as 10GB of "
            "raw downloaded observations."
        )
    else:
        benchmark_note = (
            "This small benchmark is evidence for the reproducible benchmark "
            "pipeline and the measured index effect on local hardware. It is not "
            "a 10GB result. For a 10GB claim, run the scale pipeline and document "
            "the measured table/database size."
        )
    lines = [
        "# Public Data Benchmark Results",
        "",
        "This benchmark uses public data sources and local PostgreSQL only. Raw data is not committed to the repository.",
        "",
        "## Dataset",
        "",
        f"- Dataset name: `{report['dataset_name']}`",
        f"- Records loaded: `{report['record_count']:,}`",
        f"- Query airport: `{report['airport']}`",
        f"- Query window: `{report['start_at']}` to `{report['end_at']}`",
        f"- Query limit / offset: `{report['query_limit']}` / `{report['query_offset']}`",
        (
            "- PostgreSQL relation size after load (table + indexes): "
            f"`{report['database']['table_size_mb']} MB`"
        ),
        f"- Database size after load: `{report['database']['database_size_mb']} MB`",
        "",
        "## Sources",
        "",
        "- BTS Airline On-Time Performance ZIP from TranStats PREZIP.",
        "- Iowa State Environmental Mesonet ASOS/METAR CSV export.",
        "",
        "## Query",
        "",
        "```sql",
        BENCHMARK_QUERY.strip(),
        "```",
        "",
        "## Result",
        "",
        "| Mode | Median ms | Mean ms | p95 ms | Min ms |",
        "| --- | ---: | ---: | ---: | ---: |",
        (
            f"| Baseline single-column indexes | {baseline['median_ms']} | "
            f"{baseline['mean_ms']} | {baseline['p95_ms']} | {baseline['min_ms']} |"
        ),
        (
            f"| Optimized composite index | {optimized['median_ms']} | "
            f"{optimized['mean_ms']} | {optimized['p95_ms']} | {optimized['min_ms']} |"
        ),
        "",
        f"Measured median improvement: **{report['improvement_percent']}%**.",
        "",
        "## Benchmark Method",
        "",
        f"- Warmup runs per mode: `{report['warmups']}`",
        f"- Timed iterations per mode: `{report['iterations']}`",
        "- Baseline keeps the schema's regular single-column indexes, including `observed_at`.",
        (
            "- Optimized mode replaces the broad timestamp-only index with "
            "`(dataset_name, airport_code, observed_at)` for dataset-scoped filters "
            "plus `(airport_code, observed_at)` for endpoint-style time-window pagination."
        ),
        "- PostgreSQL `ANALYZE` is run after index changes.",
        "",
        "## Environment",
        "",
        f"- Python: `{platform.python_version()}`",
        f"- OS: `{platform.platform()}`",
        f"- PostgreSQL: `{report['database']['postgres_version']}`",
        "",
        "## Airport Row Counts",
        "",
        "| Airport | Records |",
        "| --- | ---: |",
    ]
    for row in report["database"]["airport_counts"]:
        lines.append(f"| {row['airport_code']} | {row['records']:,} |")

    lines.extend(
        [
            "",
            "## Baseline Query Plan",
            "",
            "```text",
            *report["baseline"]["explain"],
            "```",
            "",
            "## Optimized Query Plan",
            "",
            "```text",
            *report["optimized"]["explain"],
            "```",
            "",
            "## Notes",
            "",
            benchmark_note,
            "",
        ]
    )
    path.write_text("\n".join(lines), encoding="utf-8")


async def run_benchmark(args: argparse.Namespace) -> dict[str, Any]:
    connection = await asyncpg.connect(normalize_database_url(args.database_url))
    try:
        start_at, end_at, record_count = await dataset_bounds(
            connection,
            args.dataset_name,
        )
        airport = args.airport or await pick_airport(connection, args.dataset_name)
        if args.start_at:
            start_at = datetime.fromisoformat(args.start_at)
        if args.end_at:
            end_at = datetime.fromisoformat(args.end_at)

        await set_optimized_indexes(connection, enabled=False)
        baseline_explain = await explain_query(
            connection,
            args.dataset_name,
            airport,
            start_at,
            end_at,
            args.limit,
            args.offset,
        )
        baseline_timings, returned_rows = await measure_query(
            connection,
            args.dataset_name,
            airport,
            start_at,
            end_at,
            args.limit,
            args.offset,
            args.iterations,
            args.warmups,
        )

        await set_optimized_indexes(connection, enabled=True)
        optimized_explain = await explain_query(
            connection,
            args.dataset_name,
            airport,
            start_at,
            end_at,
            args.limit,
            args.offset,
        )
        optimized_timings, optimized_rows = await measure_query(
            connection,
            args.dataset_name,
            airport,
            start_at,
            end_at,
            args.limit,
            args.offset,
            args.iterations,
            args.warmups,
        )

        database_metadata = await collect_database_metadata(
            connection,
            args.dataset_name,
        )
        baseline_summary = summarize(baseline_timings)
        optimized_summary = summarize(optimized_timings)
        return {
            "dataset_name": args.dataset_name,
            "airport": airport,
            "start_at": start_at.isoformat(),
            "end_at": end_at.isoformat(),
            "record_count": record_count,
            "returned_rows": returned_rows,
            "optimized_returned_rows": optimized_rows,
            "iterations": args.iterations,
            "warmups": args.warmups,
            "query_limit": args.limit,
            "query_offset": args.offset,
            "baseline": {
                "summary": baseline_summary,
                "timings_ms": [round(value, 3) for value in baseline_timings],
                "explain": baseline_explain,
            },
            "optimized": {
                "summary": optimized_summary,
                "timings_ms": [round(value, 3) for value in optimized_timings],
                "explain": optimized_explain,
            },
            "improvement_percent": improvement_percent(
                baseline_summary["median_ms"],
                optimized_summary["median_ms"],
            ),
            "database": database_metadata,
        }
    finally:
        await connection.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset-name", required=True)
    parser.add_argument("--airport")
    parser.add_argument("--start-at")
    parser.add_argument("--end-at")
    parser.add_argument("--iterations", type=int, default=100)
    parser.add_argument("--warmups", type=int, default=10)
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument("--offset", type=int, default=20_000)
    parser.add_argument(
        "--database-url",
        default=os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL),
    )
    parser.add_argument(
        "--json-output",
        type=Path,
        default=Path("docs") / "benchmark-results.json",
    )
    parser.add_argument(
        "--markdown-output",
        type=Path,
        default=Path("docs") / "benchmark-results.md",
    )
    args = parser.parse_args()

    report = asyncio.run(run_benchmark(args))
    args.json_output.parent.mkdir(parents=True, exist_ok=True)
    args.json_output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    write_markdown_report(args.markdown_output, report)
    print(
        "Median improvement: "
        f"{report['improvement_percent']}% "
        f"({report['baseline']['summary']['median_ms']} ms -> "
        f"{report['optimized']['summary']['median_ms']} ms)"
    )
    print(f"Wrote {args.markdown_output} and {args.json_output}")


if __name__ == "__main__":
    main()
