# Shortcuts for the local site. Run "make build" to rebuild docs/, "make preview" to serve it.

PYTHON ?= .venv/bin/python

.PHONY: build preview

build:
	$(PYTHON) build/build_site.py

preview:
	$(PYTHON) -m http.server 8000 --directory docs
