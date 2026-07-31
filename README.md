# FastAPI Geospatial Data Service

![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-async%20REST-009688)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1)
![Tests](https://img.shields.io/badge/tests-pytest-brightgreen)
![CI](https://img.shields.io/badge/ci-GitHub%20Actions-blue)
![License](https://img.shields.io/badge/license-MIT-green)

Public-safe backend project demonstrating Python, FastAPI, PostgreSQL, REST API design, Pydantic validation, Docker, and pytest.

The service exposes a small synthetic flight/weather dataset and supports metadata lookup, filtered records, and a simple latitude/longitude distance query. The dataset is intentionally tiny and generated for demonstration only; it does not contain private or proprietary research data.

## Project Highlights

- Async FastAPI service with route, schema, model, service, and database layers.
- PostgreSQL support through SQLAlchemy 2 async ORM and `asyncpg`.
- Alembic migration workflow with an initial schema migration.
- Public-safe synthetic CSV seed data for repeatable demos.
- Pydantic validation for query parameters and response models.
- API tests using pytest, httpx, and an isolated SQLite test database.
- GitHub Actions CI that installs dependencies, runs migrations, tests, compile checks, and OpenAPI export.

## Tech Stack

- Python 3.11+
- FastAPI
- Pydantic v2
- SQLAlchemy 2 async ORM
- Alembic migrations
- PostgreSQL with `asyncpg`
- pytest, httpx, SQLite test database
- Docker and Docker Compose

## One-Command Run

```bash
docker compose up --build
```

Then open:

- API health check: http://localhost:8000/health
- Interactive OpenAPI docs: http://localhost:8000/docs
- Dataset metadata: http://localhost:8000/datasets

## API Endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/health` | Service health check |
| `GET` | `/datasets` | Synthetic dataset metadata |
| `GET` | `/records` | List/filter flight-weather records |
| `GET` | `/records/search` | Search records by airport/date filters |
| `GET` | `/records/{record_id}` | Fetch one record |
| `GET` | `/records/nearby` | Find records within a radius of a lat/lon point |

Example distance query:

```bash
curl "http://localhost:8000/records/nearby?latitude=40.6413&longitude=-73.7781&radius_km=50"
```

Example filtered records query:

```bash
curl "http://localhost:8000/records?airport_code=JFK&limit=10"
```

## Architecture

```mermaid
flowchart LR
    Client["Client / Recruiter / API Consumer"] --> FastAPI["FastAPI Application"]
    FastAPI --> Routes["Route Layer<br/>health, datasets, records"]
    Routes --> Schemas["Pydantic Schemas<br/>validation and responses"]
    Routes --> Services["Service Layer<br/>CSV loading, distance calculation"]
    Routes --> ORM["SQLAlchemy Async ORM"]
    ORM --> Postgres["PostgreSQL"]
    Alembic["Alembic Migrations"] --> Postgres
    Seed["Synthetic CSV Dataset"] --> Services
    Services --> ORM
    Tests["pytest + httpx"] --> FastAPI
    Tests --> SQLite["Temporary SQLite test DB"]
```

## Local Development

Create and activate a virtual environment:

```bash
python -m venv .venv
.venv\Scripts\activate
```

Install dependencies:

```bash
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

Run tests:

```bash
pytest
```

Or use the included Makefile:

```bash
make install
make test
make openapi
```

Run the API locally against PostgreSQL:

```bash
docker compose up postgres
alembic upgrade head
uvicorn app.main:app --reload
```

`docker compose up --build` runs `alembic upgrade head` before starting the API. For simple local demos, the app can still create tables on startup when `CREATE_TABLES_ON_STARTUP=true`.

Create a future migration after changing SQLAlchemy models:

```bash
alembic revision --autogenerate -m "describe schema change"
alembic upgrade head
```

The synthetic CSV is seeded on startup when `SEED_DATABASE_ON_STARTUP=true` and the table is empty.

## Configuration

Copy `.env.example` to `.env` for local overrides.

| Variable | Default | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | `postgresql+asyncpg://postgres:postgres@localhost:5432/geospatial_service` | Async SQLAlchemy database URL |
| `CREATE_TABLES_ON_STARTUP` | `true` | Create tables on application startup |
| `SEED_DATABASE_ON_STARTUP` | `true` | Load sample CSV if the table is empty |
| `SAMPLE_DATASET_PATH` | `data/sample_flight_weather.csv` | Path to synthetic CSV data |

## OpenAPI Screenshot

![OpenAPI docs screenshot](docs/openapi.png)

Screenshot refresh instructions are in [docs/openapi-screenshot.md](docs/openapi-screenshot.md). To export the OpenAPI JSON:

```bash
python scripts/export_openapi.py
```

## Public Data Benchmark

The repository includes a reproducible local benchmark pipeline using public BTS Airline On-Time Performance data and Iowa State Environmental Mesonet ASOS/METAR weather exports. Raw downloaded files and processed benchmark CSVs are ignored by Git.

Small benchmark result on local PostgreSQL:

- Dataset: `public_benchmark_bts_iem_2026_01`
- Scope: January 2026, ATL/DEN/DFW flight rows with airport weather observations
- Rows loaded: `69,277`
- PostgreSQL relation size after load (table + indexes): `15.38 MB`
- Query: dataset-scoped airport/time-window pagination with `LIMIT 100 OFFSET 20000`
- Baseline: regular single-column indexes
- Optimized: composite indexes for dataset/airport/time and airport/time access
- Measured median improvement: `69.89%` (`10.352 ms` to `3.117 ms`)

Full details, query plans and environment notes are in [docs/benchmark-results.md](docs/benchmark-results.md).

10GB-scale benchmark result on local PostgreSQL:

- Dataset: `public_benchmark_bts_iem_2026_01_scaled_10gb`
- Scope: public BTS/IEM seed data scaled inside PostgreSQL with timestamp shifts and small numeric variations
- Rows loaded: `43,298,125`
- PostgreSQL relation size after load (table + indexes): `10,666.88 MB`
- Database size after load: `10,674.51 MB`
- Query: dataset-scoped airport/time-window pagination with `LIMIT 100 OFFSET 2000000`
- Baseline: regular single-column indexes, including broad `observed_at`
- Optimized: composite indexes for dataset/airport/time and airport/time access
- Measured median improvement: `87.79%` (`6863.134 ms` to `837.927 ms`)

Full details, query plans and environment notes are in [docs/benchmark-10gb-results.md](docs/benchmark-10gb-results.md).

The 10GB-scale dataset is derived from public seed data, not 10GB of raw downloaded observations. It is valid evidence for large-table PostgreSQL/API benchmarking and index-design behavior.

## Public-Safe Data Note

`data/sample_flight_weather.csv` is synthetic demonstration data. Airport coordinates are used as recognizable public reference points, while weather and flight values are fabricated for testing and API examples.

## Verification

```bash
python -m pip install -e ".[dev]"
pytest
docker compose up -d --build
python scripts/download_benchmark_data.py --year 2026 --month 1 --airports ATL,DEN,DFW --max-flight-rows 250000
python scripts/load_benchmark_data.py --csv data/processed/public_benchmark_bts_iem_2026_01.csv --dataset-name public_benchmark_bts_iem_2026_01 --replace
python scripts/run_query_benchmark.py --dataset-name public_benchmark_bts_iem_2026_01 --airport ATL
python scripts/scale_benchmark_data.py --source-dataset public_benchmark_bts_iem_2026_01 --target-dataset public_benchmark_bts_iem_2026_01_scaled_10gb --target-table-gb 10.0 --chunk-multiplier 25 --replace
python scripts/run_query_benchmark.py --dataset-name public_benchmark_bts_iem_2026_01_scaled_10gb --airport ATL --limit 100 --offset 2000000 --iterations 5 --warmups 1 --json-output docs/benchmark-10gb-results.json --markdown-output docs/benchmark-10gb-results.md
docker compose down
```

## Continuous Integration

GitHub Actions workflow: `.github/workflows/ci.yml`

The CI job runs on Python 3.11 and 3.12, starts a PostgreSQL service, applies Alembic migrations, runs tests, compiles Python files, and exports the OpenAPI schema.

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE).
