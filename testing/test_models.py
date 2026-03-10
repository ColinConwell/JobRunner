"""Tests for Pydantic config models."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from jobrunner.config.models import (
    BackendType,
    DockerConfig,
    EnvConfig,
    HostConfig,
    InstallConfig,
    InstallMethod,
    JobConfig,
    JobRunnerConfig,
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
        assert cfg.proxy_jump is None
        assert cfg.options == {}
        assert cfg.control_persist is None

    def test_with_values(self):
        cfg = SSHConfig(identity_file="~/.ssh/id_rsa", port=2222, proxy_jump="bastion")
        assert cfg.port == 2222
        assert cfg.proxy_jump == "bastion"

    def test_forward_agent(self):
        cfg = SSHConfig(forward_agent=True)
        assert cfg.forward_agent is True

    def test_options_dict(self):
        cfg = SSHConfig(options={"GSSAPIAuthentication": "yes"})
        assert cfg.options["GSSAPIAuthentication"] == "yes"


class TestResourceConfig:
    def test_defaults(self):
        cfg = ResourceConfig()
        assert cfg.gpus == 0
        assert cfg.machine_type is None
        assert cfg.zone is None
        assert cfg.disk_size_gb is None
        assert cfg.cpus is None
        assert cfg.memory is None

    def test_gpu_config(self):
        cfg = ResourceConfig(gpu_type="gb10", gpus=1, cpus=12, memory="128GB")
        assert cfg.gpu_type == "gb10"
        assert cfg.gpus == 1
        assert cfg.memory == "128GB"

    def test_gcloud_config(self):
        cfg = ResourceConfig(
            machine_type="g2-standard-4",
            gpu_type="nvidia-l4",
            gpus=1,
            zone="us-central1-a",
            disk_size_gb=200,
        )
        assert cfg.machine_type == "g2-standard-4"
        assert cfg.zone == "us-central1-a"
        assert cfg.disk_size_gb == 200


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

    def test_volumes(self):
        cfg = DockerConfig(volumes=["/data:/data", "/models:/models"])
        assert len(cfg.volumes) == 2

    def test_env_vars(self):
        cfg = DockerConfig(env={"CUDA_VISIBLE_DEVICES": "0"})
        assert cfg.env["CUDA_VISIBLE_DEVICES"] == "0"

    def test_extra_args(self):
        cfg = DockerConfig(extra_args=["--shm-size=16g"])
        assert "--shm-size=16g" in cfg.extra_args

    def test_disabled_by_default(self):
        cfg = DockerConfig()
        assert cfg.enabled is False


class TestEnvConfig:
    def test_defaults(self):
        cfg = EnvConfig()
        assert cfg.type == "venv"
        assert cfg.python_version is None

    def test_uv(self):
        cfg = EnvConfig(type="uv", python_version="3.12")
        assert cfg.type == "uv"
        assert cfg.python_version == "3.12"

    def test_conda(self):
        cfg = EnvConfig(type="conda", conda_env_file="environment.yml")
        assert cfg.type == "conda"
        assert cfg.conda_env_file == "environment.yml"


class TestInstallConfig:
    def test_apt(self):
        cfg = InstallConfig(method=InstallMethod.APT, packages=["git", "tmux", "htop"])
        assert cfg.method == InstallMethod.APT
        assert len(cfg.packages) == 3

    def test_pip(self):
        cfg = InstallConfig(method=InstallMethod.PIP, requirements_file="requirements.txt")
        assert cfg.requirements_file == "requirements.txt"

    def test_script(self):
        cfg = InstallConfig(method=InstallMethod.SCRIPT, script="bash setup.sh")
        assert cfg.script == "bash setup.sh"

    def test_uv(self):
        cfg = InstallConfig(method=InstallMethod.UV, packages=["torch", "numpy"])
        assert cfg.method == InstallMethod.UV


class TestRepoConfig:
    def test_defaults(self):
        cfg = RepoConfig(url="git@github.com:user/repo.git")
        assert cfg.branch == "main"
        assert cfg.depth == 1
        assert cfg.submodules is False
        assert cfg.clone_dir is None

    def test_full(self):
        cfg = RepoConfig(
            url="git@github.com:user/repo.git",
            branch="dev",
            clone_dir="~/projects/repo",
            depth=None,
            submodules=True,
        )
        assert cfg.branch == "dev"
        assert cfg.depth is None
        assert cfg.submodules is True


class TestHostConfig:
    def test_minimal(self):
        cfg = HostConfig(name="test", hostname="host.example.com", user="user")
        assert cfg.backend == BackendType.SSH
        assert cfg.ssh.port == 22
        assert cfg.installs == []
        assert cfg.metadata == {}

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
        assert cfg.docker.runtime == "nvidia"

    def test_gcloud_host(self):
        cfg = HostConfig(
            name="gcloud",
            hostname="",
            user="coco",
            backend=BackendType.GCLOUD,
            project="dauntless-graph-424219-n6",
            service_account="coco@after-thought.ai",
        )
        assert cfg.backend == BackendType.GCLOUD
        assert cfg.project == "dauntless-graph-424219-n6"

    def test_proxy_jump_host(self):
        cfg = HostConfig(
            name="csail",
            hostname="coats.csail.mit.edu",
            user="colinconwell",
            ssh=SSHConfig(
                proxy_jump="jump.csail.mit.edu",
                forward_agent=True,
                options={"GSSAPIAuthentication": "yes"},
            ),
        )
        assert cfg.ssh.proxy_jump == "jump.csail.mit.edu"
        assert cfg.ssh.forward_agent is True

    def test_metadata(self):
        cfg = HostConfig(
            name="test",
            hostname="host",
            user="user",
            metadata={"cloud_provider": "aws", "region": "us-east-1"},
        )
        assert cfg.metadata["cloud_provider"] == "aws"

    def test_backend_enum_values(self):
        assert BackendType.SSH.value == "ssh"
        assert BackendType.GCLOUD.value == "gcloud"
        assert BackendType.HUGGINGFACE.value == "huggingface"


class TestRunnerConfig:
    def test_defaults(self):
        cfg = RunnerConfig()
        assert cfg.type == RunnerType.SCRIPT
        assert cfg.entrypoint == ""
        assert cfg.num_nodes == 1

    def test_training(self):
        cfg = RunnerConfig(
            type=RunnerType.TRAINING,
            entrypoint="train.py",
            framework="pytorch",
            gpus_per_node=4,
            args={"epochs": 100},
        )
        assert cfg.framework == "pytorch"
        assert cfg.gpus_per_node == 4

    def test_notebook(self):
        cfg = RunnerConfig(
            type=RunnerType.NOTEBOOK,
            entrypoint="analysis.ipynb",
            kernel="python3",
            output_dir="~/outputs",
        )
        assert cfg.kernel == "python3"
        assert cfg.output_dir == "~/outputs"

    def test_distributed(self):
        cfg = RunnerConfig(
            type=RunnerType.DISTRIBUTED,
            entrypoint="train.py",
            num_nodes=4,
            gpus_per_node=8,
        )
        assert cfg.num_nodes == 4


class TestJobConfig:
    def test_minimal(self):
        cfg = JobConfig(name="test-job", host="spark")
        assert cfg.runner.type == RunnerType.SCRIPT
        assert cfg.pre_commands == []
        assert cfg.post_commands == []
        assert cfg.timeout is None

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

    def test_pre_post_commands(self):
        cfg = JobConfig(
            name="job",
            host="host",
            pre_commands=["pip install -r requirements.txt", "export FOO=bar"],
            post_commands=["echo done"],
        )
        assert len(cfg.pre_commands) == 2
        assert len(cfg.post_commands) == 1

    def test_env_vars(self):
        cfg = JobConfig(
            name="job",
            host="host",
            env={"WANDB_API_KEY": "abc123", "CUDA_VISIBLE_DEVICES": "0,1"},
        )
        assert cfg.env["WANDB_API_KEY"] == "abc123"

    def test_docker_override(self):
        cfg = JobConfig(
            name="job",
            host="host",
            docker=DockerConfig(
                enabled=True,
                image="nvcr.io/nvidia/pytorch:24.03-py3",
                volumes=["/data:/data"],
            ),
        )
        assert cfg.docker is not None
        assert cfg.docker.image == "nvcr.io/nvidia/pytorch:24.03-py3"

    def test_no_repo(self):
        cfg = JobConfig(name="job", host="host")
        assert cfg.repo is None
        assert cfg.working_dir is None


class TestJobRunnerConfig:
    def test_empty(self):
        cfg = JobRunnerConfig()
        assert cfg.hosts == {}
        assert cfg.jobs == []

    def test_with_hosts_and_jobs(self):
        cfg = JobRunnerConfig(
            hosts={
                "myhost": HostConfig(name="myhost", hostname="1.2.3.4", user="u"),
            },
            jobs=[
                JobConfig(name="myjob", host="myhost"),
            ],
        )
        assert "myhost" in cfg.hosts
        assert len(cfg.jobs) == 1


class TestRunnerTypeEnum:
    def test_all_values(self):
        assert RunnerType.SCRIPT.value == "script"
        assert RunnerType.TRAINING.value == "training"
        assert RunnerType.DOCKER.value == "docker"
        assert RunnerType.NOTEBOOK.value == "notebook"
        assert RunnerType.DISTRIBUTED.value == "distributed"


class TestInstallMethodEnum:
    def test_all_values(self):
        assert InstallMethod.APT.value == "apt"
        assert InstallMethod.PIP.value == "pip"
        assert InstallMethod.CONDA.value == "conda"
        assert InstallMethod.UV.value == "uv"
        assert InstallMethod.SCRIPT.value == "script"
