"""SSH backend using Fabric for remote execution."""

from __future__ import annotations

import os
from typing import Any

from fabric import Connection
from invoke.runners import Result as InvokeResult

from jobrunner.backends.base import Backend, CommandResult, register_backend
from jobrunner.config.models import HostConfig
from jobrunner.utils.logging import get_logger

logger = get_logger("backends.ssh")


class SSHBackend(Backend):
    """Execute commands on a remote host over SSH via Fabric."""

    def __init__(self, host: HostConfig) -> None:
        super().__init__(host)
        self._conn: Connection | None = None

    def _build_connect_kwargs(self) -> dict[str, Any]:
        connect_kwargs: dict[str, Any] = {}
        ssh = self.host.ssh

        if ssh.identity_file:
            key_path = os.path.expanduser(ssh.identity_file)
            if os.path.exists(key_path):
                connect_kwargs["key_filename"] = key_path

        return connect_kwargs

    def _build_gateway(self) -> Connection | None:
        if not self.host.ssh.proxy_jump:
            return None
        return Connection(
            self.host.ssh.proxy_jump,
            user=self.host.user,
            connect_kwargs=self._build_connect_kwargs(),
        )

    def connect(self) -> None:
        if self._conn and self.is_connected():
            return

        ssh = self.host.ssh
        gateway = self._build_gateway()

        self._conn = Connection(
            host=self.host.hostname,
            user=self.host.user,
            port=ssh.port,
            connect_kwargs=self._build_connect_kwargs(),
            gateway=gateway,
            forward_agent=ssh.forward_agent,
        )
        self._conn.open()
        logger.info("Connected to %s@%s:%d", self.host.user, self.host.hostname, ssh.port)

    def disconnect(self) -> None:
        if self._conn:
            self._conn.close()
            self._conn = None
            logger.info("Disconnected from %s", self.host.hostname)

    def is_connected(self) -> bool:
        return self._conn is not None and self._conn.is_connected

    def execute(
        self,
        command: str,
        *,
        working_dir: str | None = None,
        env: dict[str, str] | None = None,
        stream: bool = False,
        sudo: bool = False,
    ) -> CommandResult:
        if not self._conn or not self.is_connected():
            self.connect()
        assert self._conn is not None

        run_kwargs: dict[str, Any] = {
            "warn": True,
            "hide": not stream,
            "env": env,
        }

        full_cmd = command
        if working_dir:
            full_cmd = f"cd {working_dir} && {command}"

        logger.debug("Executing: %s", full_cmd)

        if sudo:
            result: InvokeResult = self._conn.sudo(full_cmd, **run_kwargs)
        else:
            result = self._conn.run(full_cmd, **run_kwargs)

        return CommandResult(
            command=command,
            exit_code=result.return_code,
            stdout=result.stdout or "",
            stderr=result.stderr or "",
        )

    def upload(self, local_path: str, remote_path: str) -> None:
        if not self._conn or not self.is_connected():
            self.connect()
        assert self._conn is not None
        self._conn.put(local_path, remote=remote_path)
        logger.info("Uploaded %s -> %s:%s", local_path, self.host.hostname, remote_path)

    def download(self, remote_path: str, local_path: str) -> None:
        if not self._conn or not self.is_connected():
            self.connect()
        assert self._conn is not None
        self._conn.get(remote_path, local=local_path)
        logger.info("Downloaded %s:%s -> %s", self.host.hostname, remote_path, local_path)


register_backend("ssh", SSHBackend)
