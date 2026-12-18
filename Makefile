# One command: `make up` (needs Docker). See README for running without Docker.
PROJECTS ?= $(HOME)/projects

.PHONY: up down journey local test

up:            ## FHIR server + CareSignal + the journey, then leave the apps running
	docker compose up --build

down:
	docker compose down -v

journey:       ## re-run the journey against the running stack
	docker compose run --rm journey

local:         ## no Docker: uses your clones in $(PROJECTS) and CareSignal on :8000
	python3 -m journey.run --caresignal http://localhost:8000 \
	  --pa-dir $(PROJECTS)/pa-requirements-checker --eob-dir $(PROJECTS)/eob-explainer

test:
	python3 -m unittest discover -s tests -v
