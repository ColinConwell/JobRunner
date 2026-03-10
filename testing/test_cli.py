"""Tests for CLI commands."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

from jobrunner.cli.main import app

runner = CliRunner()


class TestCLIHelp:
    def test_main_help(self):
        result = runner.invoke(app, ["--help"])
        assert result.exit_code == 0
        assert "Configuration-driven job execution" in result.output

    def test_run_help(self):
        result = runner.invoke(app, ["run", "--help"])
        assert result.exit_code == 0
        assert "config" in result.output.lower()

    def test_list_help(self):
        result = runner.invoke(app, ["list", "--help"])
        assert result.exit_code == 0

    def test_init_help(self):
        result = runner.invoke(app, ["init", "--help"])
        assert result.exit_code == 0

    def test_status_help(self):
        result = runner.invoke(app, ["status", "--help"])
        assert result.exit_code == 0


class TestCLIListHosts:
    def test_list_hosts(self):
        result = runner.invoke(app, ["list", "hosts"])
        assert result.exit_code == 0
        assert "spark" in result.output
        assert "gcloud" in result.output
        assert "csail" in result.output

    def test_list_hosts_no_builtin(self):
        result = runner.invoke(app, ["list", "hosts", "--no-builtin"])
        assert result.exit_code == 0
        assert "ssh-config" in result.output or result.output.strip()


class TestCLIInit:
    def test_init_creates_file(self, tmp_path):
        output = tmp_path / "test_job.yaml"
        result = runner.invoke(app, ["init", str(output), "--name", "test-init", "--host", "spark"])
        assert result.exit_code == 0
        assert output.exists()
        data = yaml.safe_load(output.read_text())
        assert data["name"] == "test-init"
        assert data["host"] == "spark"

    def test_init_default_values(self, tmp_path):
        output = tmp_path / "default.yaml"
        result = runner.invoke(app, ["init", str(output)])
        assert result.exit_code == 0
        data = yaml.safe_load(output.read_text())
        assert data["name"] == "my-job"
        assert "runner" in data


class TestCLIDryRun:
    def test_dry_run_with_builtin_host(self, tmp_path):
        job_file = tmp_path / "job.yaml"
        job_file.write_text(yaml.dump({
            "name": "dry-test",
            "host": "spark",
            "runner": {"type": "script", "entrypoint": "test.py"},
        }))
        result = runner.invoke(app, ["run", str(job_file), "--dry-run"])
        assert result.exit_code == 0
        assert "Dry run" in result.output
        assert "dry-test" in result.output

    def test_dry_run_with_repo(self, tmp_path):
        job_file = tmp_path / "job.yaml"
        job_file.write_text(yaml.dump({
            "name": "repo-test",
            "host": "spark",
            "repo": {
                "url": "git@github.com:user/repo.git",
                "clone_dir": "~/projects/repo",
            },
            "runner": {"type": "training", "entrypoint": "train.py"},
        }))
        result = runner.invoke(app, ["run", str(job_file), "--dry-run"])
        assert result.exit_code == 0
        assert "Would clone" in result.output
