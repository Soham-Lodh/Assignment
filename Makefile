install:
	pip install -e ".[dev]"
run:
	uvicorn app.main:app --reload
test:
	pytest -q
seed:
	python -m scripts.seed_data
lint:
	ruff check app tests scripts
