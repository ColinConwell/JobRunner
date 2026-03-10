"""Dockerized workload runner."""

from __future__ import annotations

from jobrunner.backends.base import Backend, CommandResult
from jobrunner.config.models import DockerConfig, HostConfig, JobConfig
from jobrunner.runners.base import Runner, register_runner
from jobrunner.utils.logging import get_logger

logger = get_logger("runners.docker")


def _build_docker_run_cmd(
    docker_cfg: DockerConfig,
    entrypoint: str,
    args: dict,
    env: dict[str, str] | None = None,
    working_dir: str | None = None,
) -> str:
    """Construct a `docker run` command from configuration."""
    parts = ["docker", "run", "--rm"]

    if docker_cfg.runtime:
        parts.extend(["--runtime", docker_cfg.runtime])

    if docker_cfg.gpu_passthrough:
        parts.append("--gpus all")

    if docker_cfg.network:
        parts.extend(["--network", docker_cfg.network])

    for volume in docker_cfg.volumes:
        parts.extend(["-v", volume])

    all_env = {**docker_cfg.env, **(env or {})}
    for k, v in all_env.items():
        parts.extend(["-e", f"{k}={v}"])

    if working_dir:
        parts.extend(["-w", working_dir])

    for extra in docker_cfg.extra_args:
        parts.append(extra)

    image = docker_cfg.image or f"jobrunner-{entrypoint}:latest"
    parts.append(image)

    if entrypoint:
        arg_str = " ".join(f"--{k}={v}" for k, v in args.items()) if args else ""
        parts.append(f"python3 {entrypoint} {arg_str}".strip())

    return " ".join(parts)


class DockerRunner(Runner):
    """Run a workload inside a Docker container."""

    def run(self, backend: Backend, job: JobConfig, host: HostConfig) -> CommandResult:
        self._run_pre_commands(backend, job)

        docker_cfg = job.docker or job.runner.docker or host.docker
        if not docker_cfg or not docker_cfg.enabled:
            raise ValueError(
                f"Docker runner requires an enabled DockerConfig for job '{job.name}'."
            )

        cmd = _build_docker_run_cmd(
            docker_cfg,
            job.runner.entrypoint,
            job.runner.args,
            env=job.env or None,
            working_dir=job.working_dir,
        )

        logger.info("Running Docker workload: %s", cmd)
        result = backend.execute(cmd, stream=True)

        self._run_post_commands(backend, job)
        return result


register_runner("docker", DockerRunner)
