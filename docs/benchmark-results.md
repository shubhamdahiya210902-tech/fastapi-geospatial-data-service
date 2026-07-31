# Public Data Benchmark Results

This benchmark uses public data sources and local PostgreSQL only. Raw data is not committed to the repository.

## Dataset

- Dataset name: `public_benchmark_bts_iem_2026_01`
- Records loaded: `69,277`
- Query airport: `ATL`
- Query window: `2026-01-01T00:00:00+00:00` to `2026-01-31T23:00:00+00:00`
- PostgreSQL relation size after load (table + indexes): `15.38 MB`
- Database size after load: `22.98 MB`

## Sources

- BTS Airline On-Time Performance ZIP from TranStats PREZIP.
- Iowa State Environmental Mesonet ASOS/METAR CSV export.

## Query

```sql
SELECT id, airport_code, observed_at, delay_minutes, flight_count
FROM flight_weather_records
WHERE dataset_name = $1
  AND airport_code = $2
  AND observed_at BETWEEN $3 AND $4
ORDER BY observed_at, airport_code
LIMIT 100 OFFSET 20000
```

## Result

| Mode | Median ms | Mean ms | p95 ms | Min ms |
| --- | ---: | ---: | ---: | ---: |
| Baseline single-column indexes | 10.352 | 11.09 | 15.279 | 8.432 |
| Optimized composite index | 3.117 | 3.249 | 4.223 | 2.463 |

Measured median improvement: **69.89%**.

## Benchmark Method

- Warmup runs per mode: `20`
- Timed iterations per mode: `200`
- Baseline keeps the schema's regular single-column indexes.
- Optimized mode adds `(dataset_name, airport_code, observed_at)` for dataset-scoped filters plus `(airport_code, observed_at)` for endpoint-style time-window pagination.
- PostgreSQL `ANALYZE` is run after index changes.

## Environment

- Python: `3.11.9`
- OS: `Windows-10-10.0.26200-SP0`
- PostgreSQL: `PostgreSQL 16.14 on x86_64-pc-linux-musl, compiled by gcc (Alpine 15.2.0) 15.2.0, 64-bit`

## Airport Row Counts

| Airport | Records |
| --- | ---: |
| DEN | 24,070 |
| ATL | 23,365 |
| DFW | 21,842 |

## Baseline Query Plan

```text
Limit  (cost=2849.02..2849.27 rows=100 width=24) (actual time=14.233..14.245 rows=100 loops=1)
  Buffers: shared hit=424
  ->  Sort  (cost=2799.02..2857.58 rows=23427 width=24) (actual time=12.608..13.548 rows=20100 loops=1)
        Sort Key: observed_at
        Sort Method: quicksort  Memory: 2411kB
        Buffers: shared hit=424
        ->  Index Scan using ix_flight_weather_records_airport_code on flight_weather_records  (cost=0.29..1098.70 rows=23427 width=24) (actual time=0.051..7.924 rows=23365 loops=1)
              Index Cond: ((airport_code)::text = 'ATL'::text)
              Filter: ((observed_at >= '2026-01-01 00:00:00+00'::timestamp with time zone) AND (observed_at <= '2026-01-31 23:00:00+00'::timestamp with time zone) AND ((dataset_name)::text = 'public_benchmark_bts_iem_2026_01'::text))
              Rows Removed by Filter: 1
              Buffers: shared hit=424
Planning:
  Buffers: shared hit=47
Planning Time: 0.395 ms
Execution Time: 14.426 ms
```

## Optimized Query Plan

```text
Limit  (cost=2655.22..2668.49 rows=100 width=24) (actual time=3.493..3.517 rows=100 loops=1)
  Buffers: shared hit=349 read=20
  ->  Index Scan using ix_fwr_benchmark_airport_observed_at on flight_weather_records  (cost=0.29..3085.71 rows=23243 width=24) (actual time=0.019..3.074 rows=20100 loops=1)
        Index Cond: (((airport_code)::text = 'ATL'::text) AND (observed_at >= '2026-01-01 00:00:00+00'::timestamp with time zone) AND (observed_at <= '2026-01-31 23:00:00+00'::timestamp with time zone))
        Filter: ((dataset_name)::text = 'public_benchmark_bts_iem_2026_01'::text)
        Rows Removed by Filter: 1
        Buffers: shared hit=349 read=20
Planning:
  Buffers: shared hit=30 read=2
Planning Time: 0.298 ms
Execution Time: 3.537 ms
```

## Notes

This small benchmark is evidence for the reproducible benchmark pipeline and the measured index effect on local hardware. It is not a 10GB result. For a 10GB claim, run the same pipeline over a larger date range and document the measured table/database size.
