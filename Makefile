# Shortcuts for the local site.
#   make build       rebuild docs/
#   make preview     serve docs/ on http://localhost:8000
#   make research    find new articles and save drafts in drafts/
#   make publish     publish finished drafts (asks first), commit and push
#   make test        rebuild, then run all tests
#   make schedule    run research automatically every day at 09:00
#   make unschedule  stop the daily run

PYTHON ?= .venv/bin/python
UNIT = seo-knowledge-hub-research
UNIT_DIR = $(HOME)/.config/systemd/user

.PHONY: build preview research publish test schedule unschedule

build:
	$(PYTHON) build/build_site.py

preview:
	$(PYTHON) -m http.server 8000 --directory docs

research:
	$(PYTHON) automation/collect.py

publish:
	$(PYTHON) automation/publish.py

test: build
	$(PYTHON) -m pytest -q

schedule:
	mkdir -p $(UNIT_DIR)
	cp automation/systemd/$(UNIT).service automation/systemd/$(UNIT).timer $(UNIT_DIR)/
	systemctl --user daemon-reload
	systemctl --user enable --now $(UNIT).timer
	systemctl --user list-timers $(UNIT).timer --no-pager

unschedule:
	systemctl --user disable --now $(UNIT).timer
	rm -f $(UNIT_DIR)/$(UNIT).service $(UNIT_DIR)/$(UNIT).timer
	systemctl --user daemon-reload
