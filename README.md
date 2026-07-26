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

## Public-Safe Data Note

`data/sample_flight_weather.csv` is synthetic demonstration data. Airport coordinates are used as recognizable public reference points, while weather and flight values are fabricated for testing and API examples.

## Verification

```bash
python -m pip install -e ".[dev]"
pytest
docker compose up --build
```

## Continuous Integration

GitHub Actions workflow: `.github/workflows/ci.yml`

The CI job runs on Python 3.11 and 3.12, starts a PostgreSQL service, applies Alembic migrations, runs tests, compiles Python files, and exports the OpenAPI schema.

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE).
