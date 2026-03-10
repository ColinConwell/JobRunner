"""Git clone / pull provisioner."""

from __future__ import annotations

from jobrunner.backends.base import Backend, CommandResult
from jobrunner.config.models import HostConfig, JobConfig
from jobrunner.provisioners.base import Provisioner
from jobrunner.utils.logging import get_logger

logger = get_logger("provisioners.git")


class GitProvisioner(Provisioner):
    """Clone or update a git repository on the remote host."""

    def provision(self, backend: Backend, job: JobConfig, host: HostConfig) -> list[CommandResult]:
        if not job.repo:
            return []

        repo = job.repo
        clone_dir = repo.clone_dir or f"~/projects/{repo.url.rstrip('/').split('/')[-1].removesuffix('.git')}"
        results: list[CommandResult] = []

        check = backend.execute(f"test -d {clone_dir}/.git")

        if check.ok:
            logger.info("Repository exists at %s, pulling latest", clone_dir)
            pull = backend.execute(
                f"git -C {clone_dir} fetch origin && git -C {clone_dir} checkout {repo.branch} && git -C {clone_dir} pull origin {repo.branch}"
            )
            results.append(pull)
        else:
            logger.info("Cloning %s into %s", repo.url, clone_dir)
            depth_flag = f"--depth={repo.depth}" if repo.depth else ""
            branch_flag = f"--branch {repo.branch}"
            submodule_flag = "--recurse-submodules" if repo.submodules else ""
            cmd = f"git clone {depth_flag} {branch_flag} {submodule_flag} {repo.url} {clone_dir}".strip()
            clone = backend.execute(cmd)
            results.append(clone)

        return results
