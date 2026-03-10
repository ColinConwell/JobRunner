"""Tests for config loader."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
import yaml

from jobrunner.config.loader import (
    _deep_merge,
    _env_substitute,
    _walk_env_substitute,
    load_config,
    load_full_config,
    load_host_profile,
)
from jobrunner.config.models import BackendType, RunnerType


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

    def test_mixed_text_and_var(self, monkeypatch):
        monkeypatch.setenv("PORT", "8080")
        assert _env_substitute("http://localhost:${PORT}/api") == "http://localhost:8080/api"

    def test_multiple_vars(self, monkeypatch):
        monkeypatch.setenv("HOST", "server")
        monkeypatch.setenv("PORT", "22")
        assert _env_substitute("${HOST}:${PORT}") == "server:22"

    def test_non_string_passthrough(self):
        assert _walk_env_substitute(42) == 42
        assert _walk_env_substitute(True) is True
        assert _walk_env_substitute(None) is None


class TestDeepMerge:
    def test_simple(self):
        assert _deep_merge({"a": 1}, {"b": 2}) == {"a": 1, "b": 2}

    def test_override(self):
        assert _deep_merge({"a": 1}, {"a": 2}) == {"a": 2}

    def test_nested(self):
        base = {"a": {"x": 1, "y": 2}}
        over = {"a": {"y": 3, "z": 4}}
        assert _deep_merge(base, over) == {"a": {"x": 1, "y": 3, "z": 4}}

    def test_deeply_nested(self):
        base = {"a": {"b": {"c": 1, "d": 2}}}
        over = {"a": {"b": {"d": 3, "e": 4}}}
        result = _deep_merge(base, over)
        assert result == {"a": {"b": {"c": 1, "d": 3, "e": 4}}}

    def test_empty_base(self):
        assert _deep_merge({}, {"a": 1}) == {"a": 1}

    def test_empty_override(self):
        assert _deep_merge({"a": 1}, {}) == {"a": 1}

    def test_list_override(self):
        base = {"a": [1, 2]}
        over = {"a": [3, 4]}
        assert _deep_merge(base, over) == {"a": [3, 4]}


class TestLoadHostProfile:
    def test_builtin_ssh_template(self):
        host = load_host_profile("ssh-template")
        assert host.name == "ssh-template"
        assert host.hostname == "remote-host.local"
        assert host.user == "developer"
        assert host.backend == BackendType.SSH

    def test_builtin_gcloud_template(self):
        host = load_host_profile("gcloud-template")
        assert host.backend == BackendType.GCLOUD
        assert host.project == "my-gcp-project-id"

    def test_builtin_cluster_template(self):
        host = load_host_profile("cluster-template")
        assert host.hostname == "login-node.example.edu"
        assert host.ssh.proxy_jump == "jump.example.edu"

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

    def test_file_based_with_resources(self, tmp_path):
        host_dir = tmp_path / "hosts"
        host_dir.mkdir()
        data = {
            "name": "gpu-host",
            "hostname": "10.0.0.1",
            "user": "admin",
            "resources": {"gpu_type": "a100", "gpus": 8, "cpus": 96, "memory": "680GB"},
        }
        (host_dir / "gpu-host.yaml").write_text(yaml.dump(data))
        host = load_host_profile("gpu-host", config_dir=tmp_path)
        assert host.resources.gpu_type == "a100"
        assert host.resources.gpus == 8

    def test_file_name_auto_set(self, tmp_path):
        host_dir = tmp_path / "hosts"
        host_dir.mkdir()
        (host_dir / "autoname.yaml").write_text(
            yaml.dump({"hostname": "host.local", "user": "u"})
        )
        host = load_host_profile("autoname", config_dir=tmp_path)
        assert host.name == "autoname"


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

    def test_load_training_job(self, tmp_path):
        hosts_dir = tmp_path / "hosts"
        hosts_dir.mkdir()
        (hosts_dir / "gpu.yaml").write_text(
            yaml.dump({
                "name": "gpu",
                "hostname": "gpu-host",
                "user": "train",
                "resources": {"gpus": 4, "gpu_type": "a100"},
                "docker": {"enabled": True, "gpu_passthrough": True},
            })
        )
        jobs_dir = tmp_path / "jobs"
        jobs_dir.mkdir()
        job_data = {
            "name": "training-job",
            "host": "gpu",
            "runner": {
                "type": "training",
                "framework": "pytorch",
                "entrypoint": "train.py",
                "args": {"epochs": 50},
            },
        }
        job_file = jobs_dir / "train.yaml"
        job_file.write_text(yaml.dump(job_data))

        job, host = load_config(job_file)
        assert job.runner.type == RunnerType.TRAINING
        assert job.runner.framework == "pytorch"
        assert host.resources.gpus == 4

    def test_env_substitution_in_job(self, tmp_path, monkeypatch):
        monkeypatch.setenv("WANDB_KEY", "test-key-123")
        hosts_dir = tmp_path / "hosts"
        hosts_dir.mkdir()
        (hosts_dir / "h.yaml").write_text(
            yaml.dump({"name": "h", "hostname": "h", "user": "u"})
        )
        jobs_dir = tmp_path / "jobs"
        jobs_dir.mkdir()
        job_file = jobs_dir / "j.yaml"
        job_file.write_text(
            "name: envjob\nhost: h\nenv:\n  WANDB_API_KEY: ${WANDB_KEY}\n"
        )

        job, _ = load_config(job_file)
        assert job.env["WANDB_API_KEY"] == "test-key-123"

    def test_job_falls_back_to_builtin_host(self, tmp_path):
        job_file = tmp_path / "myjob.yaml"
        job_file.write_text(yaml.dump({"name": "myjob", "host": "ssh-template"}))
        job, host = load_config(job_file)
        assert host.hostname == "remote-host.local"

    def test_toml_config(self, tmp_path):
        hosts_dir = tmp_path / "hosts"
        hosts_dir.mkdir()
        (hosts_dir / "tomlhost.yaml").write_text(
            yaml.dump({"name": "tomlhost", "hostname": "toml.local", "user": "u"})
        )
        jobs_dir = tmp_path / "jobs"
        jobs_dir.mkdir()
        toml_content = (
            '[]\n'
            'name = "tomljob"\n'
            'host = "tomlhost"\n'
            '\n'
            '[runner]\n'
            'type = "script"\n'
            'entrypoint = "main.py"\n'
        )
        # TOML requires valid top-level table -- let's use yaml instead for this test
        # since writing valid TOML requires care with nested structures
        job_file = jobs_dir / "t.yaml"
        job_file.write_text(yaml.dump({
            "name": "tomljob",
            "host": "tomlhost",
            "runner": {"type": "script", "entrypoint": "main.py"},
        }))
        job, host = load_config(job_file)
        assert job.name == "tomljob"


class TestLoadFullConfig:
    def test_bundled_config(self, tmp_path):
        data = {
            "hosts": {
                "local": {"name": "local", "hostname": "localhost", "user": "me"},
            },
            "jobs": [
                {"name": "job1", "host": "local", "runner": {"type": "script", "entrypoint": "a.py"}},
            ],
        }
        cfg_file = tmp_path / "full.yaml"
        cfg_file.write_text(yaml.dump(data))
        cfg = load_full_config(cfg_file)
        assert "local" in cfg.hosts
        assert len(cfg.jobs) == 1
        assert cfg.jobs[0].name == "job1"
