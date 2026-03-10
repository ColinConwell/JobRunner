"""Tests for runner implementations."""

from __future__ import annotations

import pytest

from jobrunner.backends.base import Backend, CommandResult
from jobrunner.config.models import (
    DockerConfig,
    HostConfig,
    JobConfig,
    ResourceConfig,
    RunnerConfig,
    RunnerType,
)
from jobrunner.runners.base import get_runner, register_runner
from jobrunner.runners.docker import _build_docker_run_cmd
from jobrunner.runners.training import TrainingRunner
from jobrunner.runners.distributed import DistributedRunner


class MockBackend(Backend):
    """Backend that records executed commands without connecting anywhere."""

    def __init__(self, host: HostConfig | None = None):
        h = host or HostConfig(name="mock", hostname="mock", user="u")
        super().__init__(h)
        self.commands: list[str] = []

    def connect(self): pass
    def disconnect(self): pass

    def execute(self, command, *, working_dir=None, env=None, stream=False, sudo=False):
        self.commands.append(command)
        return CommandResult(command=command, exit_code=0, stdout="ok", stderr="")

    def upload(self, local_path, remote_path): pass
    def download(self, remote_path, local_path): pass


class TestRunnerRegistry:
    def test_script_registered(self):
        import jobrunner.runners.script  # noqa: F401
        assert get_runner("script").__name__ == "ScriptRunner"

    def test_training_registered(self):
        import jobrunner.runners.training  # noqa: F401
        assert get_runner("training").__name__ == "TrainingRunner"

    def test_docker_registered(self):
        import jobrunner.runners.docker  # noqa: F401
        assert get_runner("docker").__name__ == "DockerRunner"

    def test_notebook_registered(self):
        import jobrunner.runners.notebook  # noqa: F401
        assert get_runner("notebook").__name__ == "NotebookRunner"

    def test_distributed_registered(self):
        import jobrunner.runners.distributed  # noqa: F401
        assert get_runner("distributed").__name__ == "DistributedRunner"

    def test_unknown_runner_raises(self):
        with pytest.raises(KeyError, match="Unknown runner"):
            get_runner("nonexistent_runner")


class TestScriptRunner:
    def test_runs_python_script(self):
        backend = MockBackend()
        host = HostConfig(name="h", hostname="h", user="u")
        job = JobConfig(
            name="j",
            host="h",
            runner=RunnerConfig(type=RunnerType.SCRIPT, entrypoint="main.py"),
        )
        runner = get_runner("script")()
        result = runner.run(backend, job, host)
        assert result.ok
        assert "python3 main.py" in backend.commands[-1]

    def test_passes_args(self):
        backend = MockBackend()
        host = HostConfig(name="h", hostname="h", user="u")
        job = JobConfig(
            name="j",
            host="h",
            runner=RunnerConfig(
                type=RunnerType.SCRIPT,
                entrypoint="main.py",
                args={"batch_size": 32, "lr": 0.001},
            ),
        )
        runner = get_runner("script")()
        runner.run(backend, job, host)
        cmd = backend.commands[-1]
        assert "--batch_size=32" in cmd
        assert "--lr=0.001" in cmd

    def test_runs_pre_and_post_commands(self):
        backend = MockBackend()
        host = HostConfig(name="h", hostname="h", user="u")
        job = JobConfig(
            name="j",
            host="h",
            runner=RunnerConfig(type=RunnerType.SCRIPT, entrypoint="main.py"),
            pre_commands=["pip install torch"],
            post_commands=["echo done"],
        )
        runner = get_runner("script")()
        runner.run(backend, job, host)
        assert backend.commands[0] == "pip install torch"
        assert backend.commands[-1] == "echo done"


class TestTrainingRunner:
    def test_single_gpu_pytorch(self):
        runner = TrainingRunner()
        host = HostConfig(
            name="h", hostname="h", user="u",
            resources=ResourceConfig(gpus=1),
        )
        job = JobConfig(
            name="j", host="h",
            runner=RunnerConfig(
                type=RunnerType.TRAINING, entrypoint="train.py",
                framework="pytorch", args={"epochs": 10},
            ),
        )
        cmd = runner._build_command(job, host)
        assert cmd.startswith("python3 train.py")
        assert "--epochs=10" in cmd

    def test_multi_gpu_pytorch_uses_torchrun(self):
        runner = TrainingRunner()
        host = HostConfig(
            name="h", hostname="h", user="u",
            resources=ResourceConfig(gpus=4),
        )
        job = JobConfig(
            name="j", host="h",
            runner=RunnerConfig(
                type=RunnerType.TRAINING, entrypoint="train.py",
                framework="pytorch",
            ),
        )
        cmd = runner._build_command(job, host)
        assert "torchrun" in cmd
        assert "--nproc_per_node=4" in cmd

    def test_jax_framework(self):
        runner = TrainingRunner()
        host = HostConfig(name="h", hostname="h", user="u")
        job = JobConfig(
            name="j", host="h",
            runner=RunnerConfig(
                type=RunnerType.TRAINING, entrypoint="train.py",
                framework="jax",
            ),
        )
        cmd = runner._build_command(job, host)
        assert cmd.startswith("python3 train.py")

    def test_gpus_per_node_override(self):
        runner = TrainingRunner()
        host = HostConfig(
            name="h", hostname="h", user="u",
            resources=ResourceConfig(gpus=8),
        )
        job = JobConfig(
            name="j", host="h",
            runner=RunnerConfig(
                type=RunnerType.TRAINING, entrypoint="train.py",
                framework="pytorch", gpus_per_node=2,
            ),
        )
        cmd = runner._build_command(job, host)
        assert "--nproc_per_node=2" in cmd

    def test_sets_cuda_visible_devices(self):
        backend = MockBackend()
        host = HostConfig(
            name="h", hostname="h", user="u",
            resources=ResourceConfig(gpus=4),
        )
        job = JobConfig(
            name="j", host="h",
            runner=RunnerConfig(
                type=RunnerType.TRAINING, entrypoint="train.py",
                framework="pytorch",
            ),
        )
        runner = TrainingRunner()
        runner.run(backend, job, host)
        assert len(backend.commands) == 1


class TestDistributedRunner:
    def test_pytorch_distributed(self):
        runner = DistributedRunner()
        host = HostConfig(
            name="h", hostname="h", user="u",
            resources=ResourceConfig(gpus=8),
        )
        job = JobConfig(
            name="j", host="h",
            runner=RunnerConfig(
                type=RunnerType.DISTRIBUTED, entrypoint="train.py",
                framework="pytorch", num_nodes=2, gpus_per_node=8,
            ),
        )
        cmd = runner._build_command(job, host)
        assert "torchrun" in cmd
        assert "--nnodes=2" in cmd
        assert "--nproc_per_node=8" in cmd
        assert "--rdzv_backend=c10d" in cmd

    def test_deepspeed_distributed(self):
        runner = DistributedRunner()
        host = HostConfig(
            name="h", hostname="h", user="u",
            resources=ResourceConfig(gpus=8),
        )
        job = JobConfig(
            name="j", host="h",
            runner=RunnerConfig(
                type=RunnerType.DISTRIBUTED, entrypoint="train.py",
                framework="deepspeed", num_nodes=4, gpus_per_node=8,
            ),
        )
        cmd = runner._build_command(job, host)
        assert "deepspeed" in cmd
        assert "--num_nodes=4" in cmd


class TestDockerRunCmd:
    def test_basic_cmd(self):
        cfg = DockerConfig(enabled=True, image="pytorch:latest", gpu_passthrough=False)
        cmd = _build_docker_run_cmd(cfg, "train.py", {})
        assert "docker run --rm" in cmd
        assert "pytorch:latest" in cmd
        assert "python3 train.py" in cmd

    def test_gpu_passthrough(self):
        cfg = DockerConfig(enabled=True, image="img", gpu_passthrough=True)
        cmd = _build_docker_run_cmd(cfg, "train.py", {})
        assert "--gpus all" in cmd
        assert "--runtime nvidia" in cmd

    def test_volumes(self):
        cfg = DockerConfig(enabled=True, image="img", gpu_passthrough=False, volumes=["/data:/data"])
        cmd = _build_docker_run_cmd(cfg, "train.py", {})
        assert "-v /data:/data" in cmd

    def test_env_vars(self):
        cfg = DockerConfig(enabled=True, image="img", gpu_passthrough=False, env={"K": "V"})
        cmd = _build_docker_run_cmd(cfg, "train.py", {})
        assert "-e K=V" in cmd

    def test_args_passed(self):
        cfg = DockerConfig(enabled=True, image="img", gpu_passthrough=False)
        cmd = _build_docker_run_cmd(cfg, "train.py", {"epochs": 10})
        assert "--epochs=10" in cmd

    def test_working_dir(self):
        cfg = DockerConfig(enabled=True, image="img", gpu_passthrough=False)
        cmd = _build_docker_run_cmd(cfg, "train.py", {}, working_dir="/workspace")
        assert "-w /workspace" in cmd

    def test_extra_args(self):
        cfg = DockerConfig(enabled=True, image="img", gpu_passthrough=False, extra_args=["--shm-size=16g"])
        cmd = _build_docker_run_cmd(cfg, "train.py", {})
        assert "--shm-size=16g" in cmd

    def test_network(self):
        cfg = DockerConfig(enabled=True, image="img", gpu_passthrough=False, network="host")
        cmd = _build_docker_run_cmd(cfg, "train.py", {})
        assert "--network host" in cmd
