"""Docker image provisioner."""

from __future__ import annotations

from jobrunner.backends.base import Backend, CommandResult
from jobrunner.config.models import DockerConfig, HostConfig, JobConfig
from jobrunner.provisioners.base import Provisioner
from jobrunner.utils.logging import get_logger

logger = get_logger("provisioners.docker")


def _resolve_docker_config(job: JobConfig, host: HostConfig) -> DockerConfig | None:
    """Return the effective DockerConfig, preferring job-level over host-level."""
    if job.docker and job.docker.enabled:
        return job.docker
    if job.runner.docker and job.runner.docker.enabled:
        return job.runner.docker
    if host.docker.enabled:
        return host.docker
    return None


class DockerProvisioner(Provisioner):
    """Pull or build Docker images on the remote host."""

    def provision(self, backend: Backend, job: JobConfig, host: HostConfig) -> list[CommandResult]:
        docker_cfg = _resolve_docker_config(job, host)
        if not docker_cfg:
            return []

        results: list[CommandResult] = []

        if docker_cfg.image:
            logger.info("Pulling Docker image: %s", docker_cfg.image)
            pull = backend.execute(f"docker pull {docker_cfg.image}")
            results.append(pull)
        elif docker_cfg.dockerfile:
            context = docker_cfg.build_context or "."
            tag = f"jobrunner-{job.name}:latest"
            logger.info("Building Docker image from %s", docker_cfg.dockerfile)
            build = backend.execute(
                f"docker build -f {docker_cfg.dockerfile} -t {tag} {context}",
                working_dir=job.working_dir,
            )
            results.append(build)

        return results
