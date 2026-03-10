"""Multi-node distributed training runner."""

from __future__ import annotations

from jobrunner.backends.base import Backend, CommandResult
from jobrunner.config.models import HostConfig, JobConfig
from jobrunner.runners.base import Runner, register_runner
from jobrunner.utils.logging import get_logger

logger = get_logger("runners.distributed")


class DistributedRunner(Runner):
    """Run a distributed training job across multiple nodes/GPUs.

    Currently supports PyTorch ``torchrun`` and ``deepspeed`` launchers.
    """

    def _build_command(self, job: JobConfig, host: HostConfig) -> str:
        runner_cfg = job.runner
        entrypoint = runner_cfg.entrypoint
        args = runner_cfg.args
        framework = runner_cfg.framework or "pytorch"

        num_nodes = runner_cfg.num_nodes
        gpus_per_node = runner_cfg.gpus_per_node or host.resources.gpus or 1
        arg_str = " ".join(f"--{k}={v}" for k, v in args.items()) if args else ""

        if framework == "pytorch":
            return (
                f"torchrun "
                f"--nnodes={num_nodes} "
                f"--nproc_per_node={gpus_per_node} "
                f"--rdzv_backend=c10d "
                f"{entrypoint} {arg_str}"
            ).strip()

        elif framework == "deepspeed":
            return (
                f"deepspeed "
                f"--num_nodes={num_nodes} "
                f"--num_gpus={gpus_per_node} "
                f"{entrypoint} {arg_str}"
            ).strip()

        return f"torchrun --nproc_per_node={gpus_per_node} {entrypoint} {arg_str}".strip()

    def run(self, backend: Backend, job: JobConfig, host: HostConfig) -> CommandResult:
        self._run_pre_commands(backend, job)

        cmd = self._build_command(job, host)
        logger.info("Running distributed training: %s", cmd)

        env = dict(job.env) if job.env else {}
        env.setdefault("NCCL_DEBUG", "INFO")

        result = backend.execute(
            cmd,
            working_dir=job.working_dir,
            env=env or None,
            stream=True,
        )

        self._run_post_commands(backend, job)
        return result


register_runner("distributed", DistributedRunner)
