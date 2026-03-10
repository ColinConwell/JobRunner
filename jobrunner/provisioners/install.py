"""System-level package installation provisioner."""

from __future__ import annotations

from jobrunner.backends.base import Backend, CommandResult
from jobrunner.config.models import HostConfig, InstallMethod, JobConfig
from jobrunner.provisioners.base import Provisioner
from jobrunner.utils.logging import get_logger

logger = get_logger("provisioners.install")


class InstallProvisioner(Provisioner):
    """Install system and Python packages on the remote host."""

    def provision(self, backend: Backend, job: JobConfig, host: HostConfig) -> list[CommandResult]:
        results: list[CommandResult] = []

        for install in host.installs:
            if install.script:
                logger.info("Running install script: %s", install.script)
                results.append(backend.execute(install.script))
                continue

            if not install.packages and not install.requirements_file:
                continue

            pkg_str = " ".join(install.packages)

            if install.method == InstallMethod.APT:
                logger.info("apt-get install: %s", pkg_str)
                results.append(
                    backend.execute(
                        f"apt-get update -qq && apt-get install -y -qq {pkg_str}",
                        sudo=True,
                    )
                )

            elif install.method == InstallMethod.PIP:
                cmd = f"pip install {pkg_str}"
                if install.requirements_file:
                    cmd = f"pip install -r {install.requirements_file}"
                logger.info("pip install: %s", cmd)
                results.append(backend.execute(cmd, working_dir=job.working_dir))

            elif install.method == InstallMethod.CONDA:
                logger.info("conda install: %s", pkg_str)
                results.append(backend.execute(f"conda install -y {pkg_str}"))

            elif install.method == InstallMethod.UV:
                cmd = f"uv pip install {pkg_str}"
                if install.requirements_file:
                    cmd = f"uv pip install -r {install.requirements_file}"
                logger.info("uv install: %s", cmd)
                results.append(backend.execute(cmd, working_dir=job.working_dir))

        return results
