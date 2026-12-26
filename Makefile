.PHONY: lint format typecheck test seed run fit migrate cli

lint:
	uv run ruff check .

format:
	uv run ruff format .

typecheck:
	uv run mypy app

test:
	uv run pytest

fit:
	uv run python -m app.ml.train --eval

migrate:
	uv run alembic upgrade head

seed:
	uv run python -m app.seed

run:
	uv run uvicorn app.main:app --reload

cli:
	uv run python -m app.cli
