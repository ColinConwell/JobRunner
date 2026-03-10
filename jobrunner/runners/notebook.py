"""Jupyter notebook execution runner."""

from __future__ import annotations

from jobrunner.backends.base import Backend, CommandResult
from jobrunner.config.models import HostConfig, JobConfig
from jobrunner.runners.base import Runner, register_runner
from jobrunner.utils.logging import get_logger

logger = get_logger("runners.notebook")


class NotebookRunner(Runner):
    """Execute a Jupyter notebook via nbconvert / papermill."""

    def run(self, backend: Backend, job: JobConfig, host: HostConfig) -> CommandResult:
        self._run_pre_commands(backend, job)

        entrypoint = job.runner.entrypoint
        output_dir = job.runner.output_dir or "."
        kernel = job.runner.kernel or "python3"
        args = job.runner.args

        if args:
            param_str = " ".join(f"-p {k} {v}" for k, v in args.items())
            output_nb = f"{output_dir}/{entrypoint.replace('.ipynb', '_output.ipynb')}"
            cmd = f"papermill {entrypoint} {output_nb} -k {kernel} {param_str}"
        else:
            cmd = (
                f"jupyter nbconvert --to notebook --execute "
                f"--ExecutePreprocessor.kernel_name={kernel} "
                f"--output-dir={output_dir} {entrypoint}"
            )

        logger.info("Running notebook: %s", cmd)
        result = backend.execute(
            cmd,
            working_dir=job.working_dir,
            env=job.env or None,
            stream=True,
        )

        self._run_post_commands(backend, job)
        return result


register_runner("notebook", NotebookRunner)
