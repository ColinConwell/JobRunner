"""Abstract runner interface."""

from __future__ import annotations

import abc
from typing import Any

from jobrunner.backends.base import Backend, CommandResult
from jobrunner.config.models import HostConfig, JobConfig
from jobrunner.utils.logging import get_logger

logger = get_logger("runners")


class Runner(abc.ABC):
    """A runner executes the actual workload on the remote host."""

    @abc.abstractmethod
    def run(self, backend: Backend, job: JobConfig, host: HostConfig) -> CommandResult:
        """Execute the job and return the result."""

    def _run_pre_commands(self, backend: Backend, job: JobConfig) -> list[CommandResult]:
        results: list[CommandResult] = []
        for cmd in job.pre_commands:
            logger.info("pre-command: %s", cmd)
            results.append(backend.execute(cmd, working_dir=job.working_dir, env=job.env or None))
        return results

    def _run_post_commands(self, backend: Backend, job: JobConfig) -> list[CommandResult]:
        results: list[CommandResult] = []
        for cmd in job.post_commands:
            logger.info("post-command: %s", cmd)
            results.append(backend.execute(cmd, working_dir=job.working_dir, env=job.env or None))
        return results


_RUNNER_REGISTRY: dict[str, type[Runner]] = {}


def register_runner(name: str, cls: type[Runner]) -> None:
    _RUNNER_REGISTRY[name] = cls


def get_runner(name: str) -> type[Runner]:
    if name not in _RUNNER_REGISTRY:
        raise KeyError(f"Unknown runner: {name!r}. Available: {list(_RUNNER_REGISTRY)}")
    return _RUNNER_REGISTRY[name]
