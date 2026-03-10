"""Integration tests using local config files that point to real resources.

These tests validate that config files for real infrastructure parse correctly
and produce the expected host/job model structures. They do NOT connect to
remote hosts.

Config files are discovered automatically from the devops/ directory at the
repo root. If devops/ does not exist or contains no configs, tests are skipped.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from jobrunner.config.loader import load_config, load_host_profile

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
DEVOPS_DIR = REPO_ROOT / "devops"
DEVOPS_HOSTS = DEVOPS_DIR / "hosts"
DEVOPS_JOBS = DEVOPS_DIR / "jobs"


def _skip_if_missing(path: Path):
    if not path.exists():
        pytest.skip(f"Local config not found: {path}")


def _discover_hosts() -> list[str]:
    """Return list of host profile names discovered in devops/hosts/."""
    if not DEVOPS_HOSTS.exists():
        return []
    return [p.stem for p in sorted(DEVOPS_HOSTS.glob("*.yaml")) + sorted(DEVOPS_HOSTS.glob("*.yml"))]


def _discover_jobs() -> list[str]:
    """Return list of job config filenames discovered in devops/jobs/."""
    if not DEVOPS_JOBS.exists():
        return []
    return [p.stem for p in sorted(DEVOPS_JOBS.glob("*.yaml")) + sorted(DEVOPS_JOBS.glob("*.yml"))]


# ---------------------------------------------------------------------------
# All local host configs parse cleanly
# ---------------------------------------------------------------------------


class TestAllLocalHostsParse:
    @pytest.fixture(params=_discover_hosts() or ["_none_"])
    def host_name(self, request):
        if request.param == "_none_":
            pytest.skip("No host configs found in devops/hosts/")
        return request.param

    def test_parses_cleanly(self, host_name):
        path = DEVOPS_HOSTS / f"{host_name}.yaml"
        _skip_if_missing(path)
        host = load_host_profile(host_name, config_dir=DEVOPS_DIR)
        assert host.name == host_name
        assert host.hostname is not None
        assert host.user

    def test_has_backend(self, host_name):
        path = DEVOPS_HOSTS / f"{host_name}.yaml"
        _skip_if_missing(path)
        host = load_host_profile(host_name, config_dir=DEVOPS_DIR)
        assert host.backend is not None


# ---------------------------------------------------------------------------
# All local job configs parse cleanly
# ---------------------------------------------------------------------------


class TestAllLocalJobsParse:
    @pytest.fixture(params=_discover_jobs() or ["_none_"])
    def job_name(self, request):
        if request.param == "_none_":
            pytest.skip("No job configs found in devops/jobs/")
        return request.param

    def test_parses_cleanly(self, job_name):
        path = DEVOPS_JOBS / f"{job_name}.yaml"
        _skip_if_missing(path)
        job, host = load_config(path)
        assert job.name
        assert host.name
