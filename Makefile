VENV := .venv

RUN := uv run
PYTHON := $(RUN) python
TOUCH := $(PYTHON) -c 'import sys; from pathlib import Path; Path(sys.argv[1]).touch()'

SHELL_SCRIPTS := scripts/deploy scripts/setup-deploy-env

uv.lock: pyproject.toml
	uv lock

# Build venv and install python deps.
$(VENV): uv.lock
	@echo "==> Installing environment..."
	@uv sync --frozen --all-extras
	@$(TOUCH) $@

# Convenience target to build venv
.PHONY: setup
setup: $(VENV)

.PHONY: check
check: $(VENV)
	@echo "==> Checking uv lock..."
	@uv lock --check
	@echo "==> Linting Python code..."
	@$(RUN) ruff check .
	@echo "==> Checking Python dependencies..."
	@$(RUN) deptry .
	@echo "==> Type checking Python code..."
	@$(RUN) mypy
	@echo "==> Linting workflows..."
	@$(RUN) actionlint -color
	@echo "==> Checking shell scripts..."
	@$(RUN) shellcheck $(SHELL_SCRIPTS)

.PHONY: test
test: $(VENV)
	@echo "==> Testing workflow steps..."
	@$(RUN) pytest

.PHONY: clean
clean:
	@echo "==> Cleaning ignored files..."
	@git clean -Xfd

.DEFAULT_GOAL := test
