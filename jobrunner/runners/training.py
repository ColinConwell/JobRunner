"""DNN training runner (PyTorch / JAX / TensorFlow)."""

from __future__ import annotations

from jobrunner.backends.base import Backend, CommandResult
from jobrunner.config.models import HostConfig, JobConfig
from jobrunner.runners.base import Runner, register_runner
from jobrunner.utils.logging import get_logger

logger = get_logger("runners.training")


class TrainingRunner(Runner):
    """Run a training script with framework-aware launcher configuration."""

    def _build_command(self, job: JobConfig, host: HostConfig) -> str:
        runner_cfg = job.runner
        entrypoint = runner_cfg.entrypoint
        args = runner_cfg.args
        framework = runner_cfg.framework or "pytorch"

        arg_str = " ".join(f"--{k}={v}" for k, v in args.items()) if args else ""

        gpus = runner_cfg.gpus_per_node or host.resources.gpus or 1

        if framework == "pytorch":
            if gpus > 1:
                return f"torchrun --nproc_per_node={gpus} {entrypoint} {arg_str}".strip()
            return f"python3 {entrypoint} {arg_str}".strip()

        elif framework == "jax":
            return f"python3 {entrypoint} {arg_str}".strip()

        elif framework == "tensorflow":
            return f"python3 {entrypoint} {arg_str}".strip()

        return f"python3 {entrypoint} {arg_str}".strip()

    def run(self, backend: Backend, job: JobConfig, host: HostConfig) -> CommandResult:
        self._run_pre_commands(backend, job)

        cmd = self._build_command(job, host)
        logger.info("Running training: %s", cmd)

        env = dict(job.env) if job.env else {}
        if host.resources.gpus:
            env.setdefault("CUDA_VISIBLE_DEVICES", ",".join(str(i) for i in range(host.resources.gpus)))

        result = backend.execute(
            cmd,
            working_dir=job.working_dir,
            env=env or None,
            stream=True,
        )

        self._run_post_commands(backend, job)
        return result


register_runner("training", TrainingRunner)
