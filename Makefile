PYTHON ?= python
NPM ?= npm

.PHONY: install build run test benchmark docker-run

install:
	$(PYTHON) -m pip install -r requirements.txt
	cd frontend && $(NPM) install

build:
	cd frontend && $(NPM) run build

run: build
	VOICEGUARD_SEED_SAMPLES=1 $(PYTHON) -m uvicorn src.main:app --host 0.0.0.0 --port 8000

test:
	$(PYTHON) -m pytest -v

benchmark:
	$(PYTHON) scripts/run_benchmark_cli.py --calls 2000 --workers 4 --mode hybrid

docker-run:
	docker compose up --build
