PYTHON ?= $(if $(wildcard .venv/bin/python),.venv/bin/python,python)
.PHONY: setup check up up-small down prepare submit-check
setup:
	python3 -m venv .venv && .venv/bin/python -m pip install -r requirements.txt
check:
	$(PYTHON) check_setup.py
up:
	docker compose up -d
up-small:
	docker compose -f compose.yaml -f compose.small.yaml up -d
down:
	docker compose stop
prepare:
	$(PYTHON) lab.py prepare && $(PYTHON) lab.py bank-prepare
submit-check:
	$(PYTHON) -m labkit
