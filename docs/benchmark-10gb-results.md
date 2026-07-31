# Public Data Benchmark Results

This benchmark uses public data sources and local PostgreSQL only. Raw data is not committed to the repository.

## Dataset

- Dataset name: `public_benchmark_bts_iem_2026_01_scaled_10gb`
- Records loaded: `43,298,125`
- Query airport: `ATL`
- Query window: `2026-01-01T00:00:00+00:00` to `2079-01-17T23:00:00+00:00`
- Query limit / offset: `100` / `2000000`
- PostgreSQL relation size after load (table + indexes): `10666.88 MB`
- Database size after load: `10674.51 MB`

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
LIMIT $5 OFFSET $6
```

## Result

| Mode | Median ms | Mean ms | p95 ms | Min ms |
| --- | ---: | ---: | ---: | ---: |
| Baseline single-column indexes | 6863.134 | 7011.517 | 7597.86 | 6753.29 |
| Optimized composite index | 837.927 | 831.88 | 883.601 | 783.746 |

Measured median improvement: **87.79%**.

## Benchmark Method

- Warmup runs per mode: `1`
- Timed iterations per mode: `5`
- Baseline keeps the schema's regular single-column indexes, including `observed_at`.
- Optimized mode replaces the broad timestamp-only index with `(dataset_name, airport_code, observed_at)` for dataset-scoped filters plus `(airport_code, observed_at)` for endpoint-style time-window pagination.
- PostgreSQL `ANALYZE` is run after index changes.

## Environment

- Python: `3.11.9`
- OS: `Windows-10-10.0.26200-SP0`
- PostgreSQL: `PostgreSQL 16.14 on x86_64-pc-linux-musl, compiled by gcc (Alpine 15.2.0) 15.2.0, 64-bit`

## Airport Row Counts

| Airport | Records |
| --- | ---: |
| DEN | 15,043,750 |
| ATL | 14,603,125 |
| DFW | 13,651,250 |

## Baseline Query Plan

```text
Limit  (cost=305728.89..305744.17 rows=100 width=24) (actual time=7852.818..7853.193 rows=100 loops=1)
  Buffers: shared hit=82159 read=2702492 written=56
  ->  Index Scan using ix_flight_weather_records_observed_at on flight_weather_records  (cost=0.44..2220151.80 rows=14523682 width=24) (actual time=0.101..7756.326 rows=2000100 loops=1)
        Index Cond: ((observed_at >= '2026-01-01 00:00:00+00'::timestamp with time zone) AND (observed_at <= '2079-01-17 23:00:00+00'::timestamp with time zone))
        Filter: (((dataset_name)::text = 'public_benchmark_bts_iem_2026_01_scaled_10gb'::text) AND ((airport_code)::text = 'ATL'::text))
        Rows Removed by Filter: 4000957
        Buffers: shared hit=82159 read=2702492 written=56
Planning:
  Buffers: shared hit=78 read=7
Planning Time: 1.035 ms
JIT:
  Functions: 8
  Options: Inlining false, Optimization false, Expressions true, Deforming true
  Timing: Generation 0.755 ms, Inlining 0.000 ms, Optimization 0.572 ms, Emission 16.593 ms, Total 17.920 ms
Execution Time: 7854.058 ms
```

## Optimized Query Plan

```text
Limit  (cost=1436418.00..1436489.82 rows=100 width=24) (actual time=1234.603..1234.683 rows=100 loops=1)
  Buffers: shared hit=834332 read=77012 written=25
  ->  Index Scan using ix_fwr_benchmark_dataset_airport_observed_at on flight_weather_records  (cost=0.56..10673538.03 rows=14861331 width=24) (actual time=1.179..969.303 rows=2000100 loops=1)
        Index Cond: (((dataset_name)::text = 'public_benchmark_bts_iem_2026_01_scaled_10gb'::text) AND ((airport_code)::text = 'ATL'::text) AND (observed_at >= '2026-01-01 00:00:00+00'::timestamp with time zone) AND (observed_at <= '2079-01-17 23:00:00+00'::timestamp with time zone))
        Buffers: shared hit=834332 read=77012 written=25
Planning:
  Buffers: shared hit=46 read=6
Planning Time: 2.594 ms
JIT:
  Functions: 6
  Options: Inlining true, Optimization true, Expressions true, Deforming true
  Timing: Generation 3.636 ms, Inlining 109.498 ms, Optimization 50.242 ms, Emission 50.550 ms, Total 213.926 ms
Execution Time: 1238.781 ms
```

## Notes

This is a 10GB-scale PostgreSQL benchmark derived from public BTS/IEM seed data using timestamp shifts and small numeric variations. It is valid evidence for 10GB-scale database/API performance testing, but it should not be described as 10GB of raw downloaded observations.
