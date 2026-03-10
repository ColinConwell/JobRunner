"""Python environment provisioner (venv / conda / uv)."""

from __future__ import annotations

from jobrunner.backends.base import Backend, CommandResult
from jobrunner.config.models import HostConfig, JobConfig
from jobrunner.provisioners.base import Provisioner
from jobrunner.utils.logging import get_logger

logger = get_logger("provisioners.env")


class EnvProvisioner(Provisioner):
    """Set up a Python environment on the remote host."""

    def provision(self, backend: Backend, job: JobConfig, host: HostConfig) -> list[CommandResult]:
        env_cfg = host.env
        results: list[CommandResult] = []
        wd = job.working_dir

        if env_cfg.type == "venv":
            venv_path = env_cfg.path or ".venv"
            check = backend.execute(f"test -d {venv_path}", working_dir=wd)
            if not check.ok:
                logger.info("Creating venv at %s", venv_path)
                py = f"python{env_cfg.python_version}" if env_cfg.python_version else "python3"
                results.append(backend.execute(f"{py} -m venv {venv_path}", working_dir=wd))
            if env_cfg.requirements:
                results.append(
                    backend.execute(
                        f"{venv_path}/bin/pip install -r {env_cfg.requirements}", working_dir=wd
                    )
                )

        elif env_cfg.type == "conda":
            env_name = env_cfg.path or job.name
            if env_cfg.conda_env_file:
                logger.info("Creating conda env from %s", env_cfg.conda_env_file)
                results.append(
                    backend.execute(
                        f"conda env create -f {env_cfg.conda_env_file} -n {env_name} --yes",
                        working_dir=wd,
                    )
                )
            else:
                py = env_cfg.python_version or "3.11"
                results.append(
                    backend.execute(
                        f"conda create -n {env_name} python={py} --yes", working_dir=wd
                    )
                )

        elif env_cfg.type == "uv":
            venv_path = env_cfg.path or ".venv"
            check = backend.execute(f"test -d {venv_path}", working_dir=wd)
            if not check.ok:
                logger.info("Creating uv venv at %s", venv_path)
                py_flag = f"--python {env_cfg.python_version}" if env_cfg.python_version else ""
                results.append(
                    backend.execute(f"uv venv {py_flag} {venv_path}", working_dir=wd)
                )
            if env_cfg.requirements:
                results.append(
                    backend.execute(
                        f"uv pip install --python {venv_path}/bin/python -r {env_cfg.requirements}",
                        working_dir=wd,
                    )
                )

        return results
