PYTHON ?= python

.PHONY: install run test

install:
	$(PYTHON) -m pip install -r requirements.txt

run:
	$(PYTHON) -m uvicorn app.main:app --port 8001

test:
	$(PYTHON) -m pytest -q
