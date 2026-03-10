"""Tests for provisioner pipeline and individual provisioners."""

from __future__ import annotations

import pytest

from jobrunner.backends.base import Backend, CommandResult
from jobrunner.config.models import (
    DockerConfig,
    EnvConfig,
    HostConfig,
    InstallConfig,
    InstallMethod,
    JobConfig,
    RepoConfig,
    ResourceConfig,
    RunnerConfig,
)
from jobrunner.provisioners.base import Provisioner, ProvisionerPipeline
from jobrunner.provisioners.docker import DockerProvisioner, _resolve_docker_config
from jobrunner.provisioners.env import EnvProvisioner
from jobrunner.provisioners.git import GitProvisioner
from jobrunner.provisioners.install import InstallProvisioner


class MockBackend(Backend):
    def __init__(self):
        host = HostConfig(name="mock", hostname="mock", user="u")
        super().__init__(host)
        self.commands: list[str] = []
        self._dir_exists: dict[str, bool] = {}

    def connect(self): pass
    def disconnect(self): pass

    def set_dir_exists(self, path: str, exists: bool = True):
        self._dir_exists[path] = exists

    def execute(self, command, *, working_dir=None, env=None, stream=False, sudo=False):
        self.commands.append(command)
        if command.startswith("test -d "):
            path = command.split("test -d ", 1)[1]
            exists = self._dir_exists.get(path, False)
            return CommandResult(
                command=command, exit_code=0 if exists else 1, stdout="", stderr=""
            )
        return CommandResult(command=command, exit_code=0, stdout="ok", stderr="")

    def upload(self, local_path, remote_path): pass
    def download(self, remote_path, local_path): pass


class TestProvisionerPipeline:
    def test_empty_pipeline(self):
        pipeline = ProvisionerPipeline()
        backend = MockBackend()
        host = HostConfig(name="h", hostname="h", user="u")
        job = JobConfig(name="j", host="h")
        results = pipeline.run(backend, job, host)
        assert results == []

    def test_pipeline_ordering(self):
        order = []

        class P1(Provisioner):
            def provision(self, backend, job, host):
                order.append("p1")
                return []

        class P2(Provisioner):
            def provision(self, backend, job, host):
                order.append("p2")
                return []

        pipeline = ProvisionerPipeline([P1(), P2()])
        backend = MockBackend()
        host = HostConfig(name="h", hostname="h", user="u")
        job = JobConfig(name="j", host="h")
        pipeline.run(backend, job, host)
        assert order == ["p1", "p2"]

    def test_add_method(self):
        pipeline = ProvisionerPipeline()

        class P(Provisioner):
            def provision(self, backend, job, host):
                return [CommandResult(command="test", exit_code=0, stdout="", stderr="")]

        pipeline.add(P())
        backend = MockBackend()
        host = HostConfig(name="h", hostname="h", user="u")
        job = JobConfig(name="j", host="h")
        results = pipeline.run(backend, job, host)
        assert len(results) == 1


class TestGitProvisioner:
    def test_no_repo_skips(self):
        prov = GitProvisioner()
        backend = MockBackend()
        host = HostConfig(name="h", hostname="h", user="u")
        job = JobConfig(name="j", host="h")
        results = prov.provision(backend, job, host)
        assert results == []

    def test_clones_new_repo(self):
        prov = GitProvisioner()
        backend = MockBackend()
        host = HostConfig(name="h", hostname="h", user="u")
        job = JobConfig(
            name="j", host="h",
            repo=RepoConfig(url="git@github.com:user/repo.git", clone_dir="~/projects/repo"),
        )
        results = prov.provision(backend, job, host)
        assert len(results) == 1
        clone_cmd = backend.commands[-1]
        assert "git clone" in clone_cmd
        assert "git@github.com:user/repo.git" in clone_cmd
        assert "~/projects/repo" in clone_cmd

    def test_pulls_existing_repo(self):
        prov = GitProvisioner()
        backend = MockBackend()
        backend.set_dir_exists("~/projects/repo/.git", True)
        host = HostConfig(name="h", hostname="h", user="u")
        job = JobConfig(
            name="j", host="h",
            repo=RepoConfig(url="git@github.com:user/repo.git", clone_dir="~/projects/repo"),
        )
        results = prov.provision(backend, job, host)
        assert len(results) == 1
        assert "git pull" in backend.commands[-1] or "fetch" in backend.commands[-1]

    def test_shallow_clone(self):
        prov = GitProvisioner()
        backend = MockBackend()
        host = HostConfig(name="h", hostname="h", user="u")
        job = JobConfig(
            name="j", host="h",
            repo=RepoConfig(url="git@github.com:u/r.git", depth=1),
        )
        results = prov.provision(backend, job, host)
        clone_cmd = backend.commands[-1]
        assert "--depth=1" in clone_cmd

    def test_submodules(self):
        prov = GitProvisioner()
        backend = MockBackend()
        host = HostConfig(name="h", hostname="h", user="u")
        job = JobConfig(
            name="j", host="h",
            repo=RepoConfig(url="git@github.com:u/r.git", submodules=True),
        )
        prov.provision(backend, job, host)
        clone_cmd = backend.commands[-1]
        assert "--recurse-submodules" in clone_cmd


class TestInstallProvisioner:
    def test_apt_install(self):
        prov = InstallProvisioner()
        backend = MockBackend()
        host = HostConfig(
            name="h", hostname="h", user="u",
            installs=[InstallConfig(method=InstallMethod.APT, packages=["git", "tmux"])],
        )
        job = JobConfig(name="j", host="h")
        results = prov.provision(backend, job, host)
        assert len(results) == 1
        assert "apt-get install" in backend.commands[-1]
        assert "git" in backend.commands[-1]

    def test_pip_install(self):
        prov = InstallProvisioner()
        backend = MockBackend()
        host = HostConfig(
            name="h", hostname="h", user="u",
            installs=[InstallConfig(method=InstallMethod.PIP, packages=["torch", "numpy"])],
        )
        job = JobConfig(name="j", host="h")
        prov.provision(backend, job, host)
        assert "pip install torch numpy" in backend.commands[-1]

    def test_uv_install(self):
        prov = InstallProvisioner()
        backend = MockBackend()
        host = HostConfig(
            name="h", hostname="h", user="u",
            installs=[InstallConfig(method=InstallMethod.UV, packages=["torch"])],
        )
        job = JobConfig(name="j", host="h")
        prov.provision(backend, job, host)
        assert "uv pip install torch" in backend.commands[-1]

    def test_script_install(self):
        prov = InstallProvisioner()
        backend = MockBackend()
        host = HostConfig(
            name="h", hostname="h", user="u",
            installs=[InstallConfig(script="bash setup.sh")],
        )
        job = JobConfig(name="j", host="h")
        prov.provision(backend, job, host)
        assert "bash setup.sh" in backend.commands[-1]

    def test_no_installs_skips(self):
        prov = InstallProvisioner()
        backend = MockBackend()
        host = HostConfig(name="h", hostname="h", user="u")
        job = JobConfig(name="j", host="h")
        results = prov.provision(backend, job, host)
        assert results == []


class TestDockerProvisioner:
    def test_pulls_image(self):
        prov = DockerProvisioner()
        backend = MockBackend()
        host = HostConfig(name="h", hostname="h", user="u")
        job = JobConfig(
            name="j", host="h",
            docker=DockerConfig(enabled=True, image="nvcr.io/nvidia/pytorch:24.03-py3"),
        )
        results = prov.provision(backend, job, host)
        assert len(results) == 1
        assert "docker pull" in backend.commands[-1]

    def test_builds_from_dockerfile(self):
        prov = DockerProvisioner()
        backend = MockBackend()
        host = HostConfig(name="h", hostname="h", user="u")
        job = JobConfig(
            name="j", host="h",
            docker=DockerConfig(enabled=True, dockerfile="Dockerfile"),
            working_dir="/workspace",
        )
        results = prov.provision(backend, job, host)
        assert len(results) == 1
        assert "docker build" in backend.commands[-1]

    def test_no_docker_skips(self):
        prov = DockerProvisioner()
        backend = MockBackend()
        host = HostConfig(name="h", hostname="h", user="u")
        job = JobConfig(name="j", host="h")
        results = prov.provision(backend, job, host)
        assert results == []


class TestResolveDockerConfig:
    def test_job_docker_preferred(self):
        host = HostConfig(
            name="h", hostname="h", user="u",
            docker=DockerConfig(enabled=True, image="host-image"),
        )
        job = JobConfig(
            name="j", host="h",
            docker=DockerConfig(enabled=True, image="job-image"),
        )
        cfg = _resolve_docker_config(job, host)
        assert cfg is not None
        assert cfg.image == "job-image"

    def test_host_docker_fallback(self):
        host = HostConfig(
            name="h", hostname="h", user="u",
            docker=DockerConfig(enabled=True, image="host-image"),
        )
        job = JobConfig(name="j", host="h")
        cfg = _resolve_docker_config(job, host)
        assert cfg is not None
        assert cfg.image == "host-image"


class TestEnvProvisioner:
    def test_venv_creation(self):
        prov = EnvProvisioner()
        backend = MockBackend()
        host = HostConfig(name="h", hostname="h", user="u", env=EnvConfig(type="venv"))
        job = JobConfig(name="j", host="h", working_dir="/workspace")
        results = prov.provision(backend, job, host)
        assert any("venv" in cmd for cmd in backend.commands)

    def test_uv_env(self):
        prov = EnvProvisioner()
        backend = MockBackend()
        host = HostConfig(name="h", hostname="h", user="u", env=EnvConfig(type="uv"))
        job = JobConfig(name="j", host="h", working_dir="/workspace")
        results = prov.provision(backend, job, host)
        assert any("uv venv" in cmd for cmd in backend.commands)

    def test_system_env_does_nothing(self):
        prov = EnvProvisioner()
        backend = MockBackend()
        host = HostConfig(name="h", hostname="h", user="u", env=EnvConfig(type="system"))
        job = JobConfig(name="j", host="h")
        results = prov.provision(backend, job, host)
        assert results == []
