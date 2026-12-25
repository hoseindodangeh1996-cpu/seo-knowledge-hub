# Shortcuts for the local site.
#   make build     rebuild docs/
#   make preview   serve docs/ on http://localhost:8000
#   make research  find new articles and save drafts in drafts/
#   make test      run the tests

PYTHON ?= .venv/bin/python

.PHONY: build preview research test

build:
	$(PYTHON) build/build_site.py

preview:
	$(PYTHON) -m http.server 8000 --directory docs

research:
	$(PYTHON) automation/collect.py

test: build
	$(PYTHON) -m pytest -q
