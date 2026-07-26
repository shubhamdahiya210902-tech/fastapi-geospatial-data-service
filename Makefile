.PHONY: install test compile openapi migrate run compose-up

install:
	python -m pip install --upgrade pip
	python -m pip install -e ".[dev]"

test:
	pytest

compile:
	python -m compileall app scripts tests migrations

openapi:
	python scripts/export_openapi.py

migrate:
	alembic upgrade head

run:
	uvicorn app.main:app --reload

compose-up:
	docker compose up --build
