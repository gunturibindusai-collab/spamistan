install:
	python -m pip install -r requirements.txt
	python -m pip install -r requirements-dev.txt
run:
	python app.py
test:
	python -m pytest --cov=spamistan --cov=spam --cov-fail-under=85
lint:
	python -m ruff check .
	python -m mypy
format:
	python -m ruff format .
docker-build:
	docker build -t spamistan .
