"""Plain Python script runner."""

from __future__ import annotations

from jobrunner.backends.base import Backend, CommandResult
from jobrunner.config.models import HostConfig, JobConfig
from jobrunner.runners.base import Runner, register_runner
from jobrunner.utils.logging import get_logger

logger = get_logger("runners.script")


class ScriptRunner(Runner):
    """Run a Python script on the remote host."""

    def run(self, backend: Backend, job: JobConfig, host: HostConfig) -> CommandResult:
        self._run_pre_commands(backend, job)

        entrypoint = job.runner.entrypoint
        args = job.runner.args
        arg_str = " ".join(f"--{k}={v}" for k, v in args.items()) if args else ""
        cmd = f"python3 {entrypoint} {arg_str}".strip()

        logger.info("Running script: %s", cmd)
        result = backend.execute(
            cmd,
            working_dir=job.working_dir,
            env=job.env or None,
            stream=True,
        )

        self._run_post_commands(backend, job)
        return result


register_runner("script", ScriptRunner)
