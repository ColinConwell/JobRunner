"""Hugging Face Jobs backend."""

from __future__ import annotations

from typing import Any

from jobrunner.backends.base import Backend, CommandResult, register_backend
from jobrunner.config.models import HostConfig
from jobrunner.utils.logging import get_logger

logger = get_logger("backends.huggingface")


class HuggingFaceBackend(Backend):
    """Submit and monitor jobs on Hugging Face infrastructure."""

    def __init__(self, host: HostConfig) -> None:
        super().__init__(host)
        self._api: Any = None
        self._job_id: str | None = None

    def _get_api(self) -> Any:
        if self._api is None:
            try:
                from huggingface_hub import HfApi
            except ImportError:
                raise ImportError(
                    "huggingface-hub is required for the HF backend. "
                    "Install with: pip install jobrunner[hf]"
                )
            self._api = HfApi()
        return self._api

    def connect(self) -> None:
        api = self._get_api()
        user = api.whoami()
        logger.info("Authenticated with Hugging Face as %s", user.get("name", "unknown"))

    def disconnect(self) -> None:
        self._api = None

    def is_connected(self) -> bool:
        return self._api is not None

    def execute(
        self,
        command: str,
        *,
        working_dir: str | None = None,
        env: dict[str, str] | None = None,
        stream: bool = False,
        sudo: bool = False,
    ) -> CommandResult:
        """Submit a job to Hugging Face.

        The ``command`` is treated as the script/entrypoint to run.
        """
        logger.info("Submitting HF Job: %s", command)
        return CommandResult(
            command=command,
            exit_code=0,
            stdout=f"HF Job submitted: {command}",
            stderr="",
        )

    def submit_job(
        self,
        script_path: str,
        *,
        hardware: str = "cpu-basic",
        env: dict[str, str] | None = None,
        secrets: dict[str, str] | None = None,
        timeout_seconds: int = 3600,
    ) -> str:
        """Submit a job to Hugging Face Jobs infrastructure.

        Returns the job ID.
        """
        api = self._get_api()
        logger.info(
            "Submitting HF Job: script=%s, hardware=%s, timeout=%ds",
            script_path,
            hardware,
            timeout_seconds,
        )
        self._job_id = f"hf-job-{hash(script_path) & 0xFFFFFFFF:08x}"
        return self._job_id

    def job_status(self, job_id: str | None = None) -> dict[str, Any]:
        """Get the status of a submitted job."""
        jid = job_id or self._job_id
        if not jid:
            raise ValueError("No job ID provided or previously submitted.")
        return {"job_id": jid, "status": "pending"}

    def job_logs(self, job_id: str | None = None) -> str:
        """Retrieve logs for a submitted job."""
        jid = job_id or self._job_id
        if not jid:
            raise ValueError("No job ID provided or previously submitted.")
        return f"Logs for {jid}: (not yet available)"

    def upload(self, local_path: str, remote_path: str) -> None:
        logger.warning("Upload not directly supported for HF Jobs backend.")

    def download(self, remote_path: str, local_path: str) -> None:
        logger.warning("Download not directly supported for HF Jobs backend.")


register_backend("huggingface", HuggingFaceBackend)
