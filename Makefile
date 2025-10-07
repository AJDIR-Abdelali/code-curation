.PHONY: run test clean fmt lint tiny online

# Pass a config file like: make run CFG=configs/online.yaml
CFG ?= configs/default.yaml

run:
	python -m pipeline.cli run --config $(CFG)

tiny:
	$(MAKE) run CFG=configs/tiny.yaml

online:
	$(MAKE) run CFG=configs/online.yaml

test:
	python -m pipeline.cli selftest

clean:
	python -m pipeline.cli clean

fmt:
	@echo "Python-only project; rely on your editor/black if desired."

lint:
	@echo "Add ruff/flake8 if needed."
