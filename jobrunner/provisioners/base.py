"""Abstract provisioner interface."""

from __future__ import annotations

import abc

from jobrunner.backends.base import Backend, CommandResult
from jobrunner.config.models import HostConfig, JobConfig


class Provisioner(abc.ABC):
    """A provisioner prepares the remote environment before a job runs."""

    @abc.abstractmethod
    def provision(self, backend: Backend, job: JobConfig, host: HostConfig) -> list[CommandResult]:
        """Run provisioning steps and return results for each."""


class ProvisionerPipeline:
    """Run a sequence of provisioners in order."""

    def __init__(self, provisioners: list[Provisioner] | None = None) -> None:
        self._provisioners = provisioners or []

    def add(self, provisioner: Provisioner) -> "ProvisionerPipeline":
        self._provisioners.append(provisioner)
        return self

    def run(self, backend: Backend, job: JobConfig, host: HostConfig) -> list[CommandResult]:
        results: list[CommandResult] = []
        for p in self._provisioners:
            results.extend(p.provision(backend, job, host))
        return results
