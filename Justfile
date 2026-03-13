set shell := ["bash", "-eu", "-o", "pipefail", "-c"]

project_root := justfile_directory()

# ============================================================================
# Development
# ============================================================================

# Install the package in editable mode with all extras
install:
	uv pip install -e ".[all,dev]"

# Install core only (no optional backends)
install-core:
	uv pip install -e ".[dev]"

# Sync dependencies from pyproject.toml
sync:
	uv sync --all-extras

# ============================================================================
# Testing
# ============================================================================

# Run all tests
test *args='':
	python -m pytest testing/ {{args}}

# Run tests with verbose output
test-v *args='':
	python -m pytest testing/ -v {{args}}

# Run only unit tests (skip integration / local-config tests)
test-unit:
	python -m pytest testing/ -v --ignore=testing/local

# Run integration tests against real hosts (requires devops/ configs)
test-integration:
	python -m pytest testing/local/ -v

# Run tests with coverage
test-cov:
	python -m pytest testing/ --cov=jobrunner --cov-report=term-missing

# ============================================================================
# Linting & Formatting
# ============================================================================

# Lint the codebase
lint:
	ruff check jobrunner/ testing/

# Auto-fix lint issues
lint-fix:
	ruff check --fix jobrunner/ testing/

# Format code
fmt:
	ruff format jobrunner/ testing/

# Check formatting without modifying
fmt-check:
	ruff format --check jobrunner/ testing/

# ============================================================================
# CLI Shortcuts
# ============================================================================

# Run a job config (dry-run by default)
run config *args='--dry-run':
	jobrunner run {{config}} {{args}}

# Run a job config for real
run-live config *args='':
	jobrunner run {{config}} {{args}}

# List available hosts
hosts:
	jobrunner list hosts

# List available job configs
jobs:
	jobrunner list jobs

# Check host connectivity
status *host='':
	jobrunner status {{host}}

# Scaffold a new job config
init output='job.yaml' *args='':
	jobrunner init {{output}} {{args}}

# ============================================================================
# Integration Test Jobs (devops/tests)
# ============================================================================

# Run all integration test jobs (dry-run by default)
test-jobs *args='--dry-run':
	python devops/tests/run_all.py {{args}}

# Run integration test jobs for real
test-jobs-live *args='':
	python devops/tests/run_all.py {{args}}

# Run a specific task on a specific host
test-job task host *args='':
	python devops/tests/run_all.py --task {{task}} --host {{host}} {{args}}

# Sync results from remote hosts only
test-sync *args='':
	python devops/tests/run_all.py --sync-only {{args}}

# ============================================================================
# Remote Operations
# ============================================================================

# SSH into a host by name
ssh-into host:
	ssh -o StrictHostKeyChecking=no {{host}}

# Forward a port from a remote host
forward-port host port:
	ssh -o StrictHostKeyChecking=no {{host}} -L {{port}}:localhost:{{port}} -N

# Tail remote logs
tail-log host log_path='~/experiment.log':
	ssh -o StrictHostKeyChecking=no {{host}} "tail -n +1 -F {{log_path}}"

# ============================================================================
# Build & Release
# ============================================================================

# Build the package
build:
	python -m build

# Build Docker image
docker-build tag='jobrunner:latest':
	docker build -t {{tag}} .

# Run inside Docker
docker-run tag='jobrunner:latest' *args='--help':
	docker run --rm {{tag}} {{args}}

# ============================================================================
# Cleanup
# ============================================================================

# Remove build artifacts and caches
clean:
	rm -rf build/ dist/ *.egg-info/ .pytest_cache/ .coverage .ruff_cache/
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
