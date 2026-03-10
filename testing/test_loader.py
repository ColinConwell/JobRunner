"""Tests for config loader."""

from __future__ import annotations

import os
import textwrap
from pathlib import Path

import pytest
import yaml

from jobrunner.config.loader import (
    _deep_merge,
    _env_substitute,
    _walk_env_substitute,
    load_config,
    load_host_profile,
)


class TestEnvSubstitute:
    def test_curly_brace_syntax(self, monkeypatch):
        monkeypatch.setenv("MY_VAR", "hello")
        assert _env_substitute("${MY_VAR}") == "hello"

    def test_dollar_syntax(self, monkeypatch):
        monkeypatch.setenv("FOO", "bar")
        assert _env_substitute("$FOO") == "bar"

    def test_missing_var_preserved(self):
        assert _env_substitute("${NONEXISTENT_VAR_XYZ}") == "${NONEXISTENT_VAR_XYZ}"

    def test_walk_nested(self, monkeypatch):
        monkeypatch.setenv("KEY", "val")
        data = {"a": "${KEY}", "b": ["${KEY}"], "c": {"d": "${KEY}"}}
        result = _walk_env_substitute(data)
        assert result == {"a": "val", "b": ["val"], "c": {"d": "val"}}


class TestDeepMerge:
    def test_simple(self):
        assert _deep_merge({"a": 1}, {"b": 2}) == {"a": 1, "b": 2}

    def test_override(self):
        assert _deep_merge({"a": 1}, {"a": 2}) == {"a": 2}

    def test_nested(self):
        base = {"a": {"x": 1, "y": 2}}
        over = {"a": {"y": 3, "z": 4}}
        assert _deep_merge(base, over) == {"a": {"x": 1, "y": 3, "z": 4}}


class TestLoadHostProfile:
    def test_builtin_spark(self):
        host = load_host_profile("spark")
        assert host.name == "spark"
        assert host.hostname == "dgx-spark-coquito"

    def test_builtin_gcloud(self):
        host = load_host_profile("gcloud")
        assert host.backend.value == "gcloud"
        assert host.project == "dauntless-graph-424219-n6"

    def test_unknown_raises(self):
        with pytest.raises(FileNotFoundError, match="not found"):
            load_host_profile("nonexistent-host-xyz")

    def test_file_based(self, tmp_path):
        host_dir = tmp_path / "hosts"
        host_dir.mkdir()
        (host_dir / "myhost.yaml").write_text(
            yaml.dump({"name": "myhost", "hostname": "1.2.3.4", "user": "testuser"})
        )
        host = load_host_profile("myhost", config_dir=tmp_path)
        assert host.hostname == "1.2.3.4"
        assert host.user == "testuser"


class TestLoadConfig:
    def test_load_job(self, tmp_path):
        hosts_dir = tmp_path / "hosts"
        hosts_dir.mkdir()
        (hosts_dir / "testhost.yaml").write_text(
            yaml.dump({"name": "testhost", "hostname": "10.0.0.1", "user": "u"})
        )
        jobs_dir = tmp_path / "jobs"
        jobs_dir.mkdir()
        job_data = {
            "name": "myjob",
            "host": "testhost",
            "runner": {"type": "script", "entrypoint": "run.py"},
        }
        job_file = jobs_dir / "myjob.yaml"
        job_file.write_text(yaml.dump(job_data))

        job, host = load_config(job_file)
        assert job.name == "myjob"
        assert host.hostname == "10.0.0.1"

    def test_missing_file_raises(self):
        with pytest.raises(FileNotFoundError):
            load_config("/nonexistent/path.yaml")
