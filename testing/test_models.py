"""Tests for Pydantic config models."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from jobrunner.config.models import (
    BackendType,
    DockerConfig,
    HostConfig,
    InstallConfig,
    InstallMethod,
    JobConfig,
    RepoConfig,
    ResourceConfig,
    RunnerConfig,
    RunnerType,
    SSHConfig,
)


class TestSSHConfig:
    def test_defaults(self):
        cfg = SSHConfig()
        assert cfg.port == 22
        assert cfg.identity_file is None
        assert cfg.forward_agent is False

    def test_with_values(self):
        cfg = SSHConfig(identity_file="~/.ssh/id_rsa", port=2222, proxy_jump="bastion")
        assert cfg.port == 2222
        assert cfg.proxy_jump == "bastion"


class TestResourceConfig:
    def test_defaults(self):
        cfg = ResourceConfig()
        assert cfg.gpus == 0
        assert cfg.machine_type is None

    def test_gpu_config(self):
        cfg = ResourceConfig(gpu_type="gb10", gpus=1, cpus=12, memory="128GB")
        assert cfg.gpu_type == "gb10"
        assert cfg.gpus == 1


class TestDockerConfig:
    def test_gpu_passthrough_sets_nvidia_runtime(self):
        cfg = DockerConfig(enabled=True, gpu_passthrough=True)
        assert cfg.runtime == "nvidia"

    def test_explicit_runtime_not_overridden(self):
        cfg = DockerConfig(enabled=True, gpu_passthrough=True, runtime="custom")
        assert cfg.runtime == "custom"

    def test_no_passthrough(self):
        cfg = DockerConfig(enabled=True, gpu_passthrough=False)
        assert cfg.runtime is None


class TestHostConfig:
    def test_minimal(self):
        cfg = HostConfig(name="test", hostname="host.example.com", user="user")
        assert cfg.backend == BackendType.SSH
        assert cfg.ssh.port == 22

    def test_full(self):
        cfg = HostConfig(
            name="spark",
            hostname="dgx-spark-coquito",
            user="colinconwell",
            backend=BackendType.SSH,
            ssh=SSHConfig(port=22, identity_file="~/.ssh/key"),
            resources=ResourceConfig(gpus=1, gpu_type="gb10"),
            docker=DockerConfig(enabled=True, gpu_passthrough=True),
            installs=[InstallConfig(method=InstallMethod.APT, packages=["git"])],
        )
        assert cfg.resources.gpus == 1
        assert len(cfg.installs) == 1


class TestJobConfig:
    def test_minimal(self):
        cfg = JobConfig(name="test-job", host="spark")
        assert cfg.runner.type == RunnerType.SCRIPT
        assert cfg.pre_commands == []

    def test_working_dir_from_repo(self):
        cfg = JobConfig(
            name="test-job",
            host="spark",
            repo=RepoConfig(url="git@github.com:u/r.git", clone_dir="/home/user/r"),
        )
        assert cfg.working_dir == "/home/user/r"

    def test_explicit_working_dir(self):
        cfg = JobConfig(
            name="test-job",
            host="spark",
            repo=RepoConfig(url="git@github.com:u/r.git", clone_dir="/home/user/r"),
            working_dir="/custom/dir",
        )
        assert cfg.working_dir == "/custom/dir"

    def test_training_runner(self):
        cfg = JobConfig(
            name="train",
            host="spark",
            runner=RunnerConfig(
                type=RunnerType.TRAINING,
                entrypoint="train.py",
                args={"epochs": 100, "lr": 0.001},
                framework="pytorch",
            ),
        )
        assert cfg.runner.framework == "pytorch"
        assert cfg.runner.args["epochs"] == 100
