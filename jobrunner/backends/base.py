"""Abstract backend protocol for remote execution."""

from __future__ import annotations

import abc
from dataclasses import dataclass, field
from typing import IO, Any

from jobrunner.config.models import HostConfig


@dataclass
class CommandResult:
    """Result of a remote command execution."""

    command: str
    exit_code: int
    stdout: str
    stderr: str

    @property
    def ok(self) -> bool:
        return self.exit_code == 0

    def raise_on_error(self, msg: str = "") -> None:
        if not self.ok:
            detail = msg or f"Command failed (exit {self.exit_code}): {self.command}"
            raise RuntimeError(f"{detail}\nstderr: {self.stderr}")


class Backend(abc.ABC):
    """Protocol that every execution backend must implement."""

    def __init__(self, host: HostConfig) -> None:
        self.host = host

    @abc.abstractmethod
    def connect(self) -> None:
        """Establish a connection to the remote host."""

    @abc.abstractmethod
    def disconnect(self) -> None:
        """Close the connection."""

    @abc.abstractmethod
    def execute(
        self,
        command: str,
        *,
        working_dir: str | None = None,
        env: dict[str, str] | None = None,
        stream: bool = False,
        sudo: bool = False,
    ) -> CommandResult:
        """Execute a command on the remote host."""

    @abc.abstractmethod
    def upload(self, local_path: str, remote_path: str) -> None:
        """Upload a file to the remote host."""

    @abc.abstractmethod
    def download(self, remote_path: str, local_path: str) -> None:
        """Download a file from the remote host."""

    def is_connected(self) -> bool:
        """Check if the backend has an active connection."""
        return False

    def __enter__(self) -> "Backend":
        self.connect()
        return self

    def __exit__(self, *exc: Any) -> None:
        self.disconnect()


_REGISTRY: dict[str, type[Backend]] = {}


def register_backend(name: str, cls: type[Backend]) -> None:
    _REGISTRY[name] = cls


def get_backend(name: str) -> type[Backend]:
    if name not in _REGISTRY:
        raise KeyError(f"Unknown backend: {name!r}. Available: {list(_REGISTRY)}")
    return _REGISTRY[name]
