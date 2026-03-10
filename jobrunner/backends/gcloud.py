"""Google Cloud Compute Engine backend."""

from __future__ import annotations

import json
import shutil
import subprocess
from typing import Any

from jobrunner.backends.base import Backend, CommandResult, register_backend
from jobrunner.config.models import HostConfig
from jobrunner.utils.logging import get_logger

logger = get_logger("backends.gcloud")


def _run_gcloud(*args: str, project: str | None = None) -> CommandResult:
    """Run a gcloud CLI command and return a CommandResult."""
    cmd = ["gcloud", *args, "--format=json"]
    if project:
        cmd.extend(["--project", project])

    logger.debug("gcloud: %s", " ".join(cmd))
    proc = subprocess.run(cmd, capture_output=True, text=True)
    return CommandResult(
        command=" ".join(cmd),
        exit_code=proc.returncode,
        stdout=proc.stdout,
        stderr=proc.stderr,
    )


class GCloudBackend(Backend):
    """Manage and execute on Google Cloud Compute Engine instances."""

    def __init__(self, host: HostConfig) -> None:
        super().__init__(host)
        self._project = host.project or ""
        self._zone = host.resources.zone or "us-central1-a"
        self._instance_name = host.hostname or host.name
        self._ssh_backend: Backend | None = None

    def _gcloud(self, *args: str) -> CommandResult:
        return _run_gcloud(*args, project=self._project)

    def create_instance(self) -> CommandResult:
        """Create a Compute Engine VM from the host's resource config."""
        res = self.host.resources
        cmd = [
            "compute",
            "instances",
            "create",
            self._instance_name,
            f"--zone={self._zone}",
            f"--machine-type={res.machine_type or 'n1-standard-4'}",
        ]

        if res.gpus and res.gpu_type:
            cmd.append(f"--accelerator=type={res.gpu_type},count={res.gpus}")
            cmd.append("--maintenance-policy=TERMINATE")

        if res.disk_size_gb:
            cmd.append(f"--boot-disk-size={res.disk_size_gb}GB")

        cmd.append("--image-family=ubuntu-2204-lts")
        cmd.append("--image-project=ubuntu-os-cloud")

        result = self._gcloud(*cmd)
        if result.ok:
            logger.info("Created instance %s in %s", self._instance_name, self._zone)
            self._update_hostname_from_instance()
        else:
            logger.error("Failed to create instance: %s", result.stderr)
        return result

    def _update_hostname_from_instance(self) -> None:
        """Fetch the external IP of the instance and update the host config."""
        result = self._gcloud(
            "compute",
            "instances",
            "describe",
            self._instance_name,
            f"--zone={self._zone}",
        )
        if result.ok:
            try:
                data = json.loads(result.stdout)
                interfaces = data.get("networkInterfaces", [])
                if interfaces:
                    access_configs = interfaces[0].get("accessConfigs", [])
                    if access_configs:
                        ip = access_configs[0].get("natIP", "")
                        if ip:
                            self.host.hostname = ip
                            logger.info("Instance IP: %s", ip)
            except (json.JSONDecodeError, KeyError, IndexError):
                pass

    def connect(self) -> None:
        """Connect to the GCloud instance via SSH after ensuring it exists."""
        describe = self._gcloud(
            "compute",
            "instances",
            "describe",
            self._instance_name,
            f"--zone={self._zone}",
        )
        if not describe.ok:
            logger.info("Instance not found, creating...")
            create = self.create_instance()
            create.raise_on_error("Failed to create GCloud instance")

        self._update_hostname_from_instance()

        from jobrunner.backends.ssh import SSHBackend

        self._ssh_backend = SSHBackend(self.host)
        self._ssh_backend.connect()

    def disconnect(self) -> None:
        if self._ssh_backend:
            self._ssh_backend.disconnect()
            self._ssh_backend = None

    def is_connected(self) -> bool:
        return self._ssh_backend is not None and self._ssh_backend.is_connected()

    def execute(
        self,
        command: str,
        *,
        working_dir: str | None = None,
        env: dict[str, str] | None = None,
        stream: bool = False,
        sudo: bool = False,
    ) -> CommandResult:
        if not self._ssh_backend:
            self.connect()
        assert self._ssh_backend is not None
        return self._ssh_backend.execute(
            command, working_dir=working_dir, env=env, stream=stream, sudo=sudo
        )

    def upload(self, local_path: str, remote_path: str) -> None:
        if not self._ssh_backend:
            self.connect()
        assert self._ssh_backend is not None
        self._ssh_backend.upload(local_path, remote_path)

    def download(self, remote_path: str, local_path: str) -> None:
        if not self._ssh_backend:
            self.connect()
        assert self._ssh_backend is not None
        self._ssh_backend.download(remote_path, local_path)

    def delete_instance(self) -> CommandResult:
        """Delete the Compute Engine instance."""
        result = self._gcloud(
            "compute",
            "instances",
            "delete",
            self._instance_name,
            f"--zone={self._zone}",
            "--quiet",
        )
        if result.ok:
            logger.info("Deleted instance %s", self._instance_name)
        return result

    def stop_instance(self) -> CommandResult:
        return self._gcloud(
            "compute", "instances", "stop", self._instance_name, f"--zone={self._zone}"
        )

    def start_instance(self) -> CommandResult:
        return self._gcloud(
            "compute", "instances", "start", self._instance_name, f"--zone={self._zone}"
        )


register_backend("gcloud", GCloudBackend)
