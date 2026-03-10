"""Pydantic v2 configuration models for JobRunner."""

from __future__ import annotations

import enum
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, model_validator


class BackendType(str, enum.Enum):
    SSH = "ssh"
    GCLOUD = "gcloud"
    HUGGINGFACE = "huggingface"


class RunnerType(str, enum.Enum):
    SCRIPT = "script"
    TRAINING = "training"
    DOCKER = "docker"
    NOTEBOOK = "notebook"
    DISTRIBUTED = "distributed"


class InstallMethod(str, enum.Enum):
    APT = "apt"
    PIP = "pip"
    CONDA = "conda"
    UV = "uv"
    SCRIPT = "script"


# ---------------------------------------------------------------------------
# Sub-configs
# ---------------------------------------------------------------------------


class SSHConfig(BaseModel):
    """SSH connection parameters."""

    identity_file: str | None = None
    port: int = 22
    proxy_jump: str | None = None
    options: dict[str, str] = Field(default_factory=dict)
    forward_agent: bool = False
    control_persist: str | None = None


class ResourceConfig(BaseModel):
    """Compute resource specification."""

    machine_type: str | None = None
    gpus: int = 0
    gpu_type: str | None = None
    cpus: int | None = None
    memory: str | None = None
    zone: str | None = None
    disk_size_gb: int | None = None


class DockerConfig(BaseModel):
    """Docker container configuration."""

    enabled: bool = False
    image: str | None = None
    dockerfile: str | None = None
    build_context: str | None = None
    volumes: list[str] = Field(default_factory=list)
    env: dict[str, str] = Field(default_factory=dict)
    gpu_passthrough: bool = True
    runtime: str | None = None
    network: str | None = None
    extra_args: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _set_nvidia_runtime(self) -> "DockerConfig":
        if self.gpu_passthrough and self.runtime is None:
            self.runtime = "nvidia"
        return self


class InstallConfig(BaseModel):
    """Package / dependency installation step."""

    method: InstallMethod = InstallMethod.PIP
    packages: list[str] = Field(default_factory=list)
    script: str | None = None
    requirements_file: str | None = None


class EnvConfig(BaseModel):
    """Python environment setup."""

    type: str = "venv"  # venv | conda | uv | system
    python_version: str | None = None
    path: str | None = None
    requirements: str | None = None
    conda_env_file: str | None = None


class RepoConfig(BaseModel):
    """Git repository specification."""

    url: str
    branch: str = "main"
    clone_dir: str | None = None
    depth: int | None = 1
    submodules: bool = False


# ---------------------------------------------------------------------------
# Top-level configs
# ---------------------------------------------------------------------------


class HostConfig(BaseModel):
    """Remote host profile."""

    name: str
    hostname: str
    user: str
    backend: BackendType = BackendType.SSH

    ssh: SSHConfig = Field(default_factory=SSHConfig)
    resources: ResourceConfig = Field(default_factory=ResourceConfig)
    docker: DockerConfig = Field(default_factory=DockerConfig)
    env: EnvConfig = Field(default_factory=EnvConfig)
    installs: list[InstallConfig] = Field(default_factory=list)

    # GCloud-specific fields
    project: str | None = None
    service_account: str | None = None

    # Arbitrary extra metadata
    metadata: dict[str, Any] = Field(default_factory=dict)


class RunnerConfig(BaseModel):
    """Job runner specification."""

    type: RunnerType = RunnerType.SCRIPT
    entrypoint: str = ""
    args: dict[str, Any] = Field(default_factory=dict)
    docker: DockerConfig | None = None

    # Training-specific
    framework: str | None = None  # pytorch | jax | tensorflow
    num_nodes: int = 1
    gpus_per_node: int | None = None

    # Notebook-specific
    output_dir: str | None = None
    kernel: str | None = None


class JobConfig(BaseModel):
    """Complete job specification."""

    name: str
    host: str  # references a HostConfig name

    repo: RepoConfig | None = None
    runner: RunnerConfig = Field(default_factory=RunnerConfig)
    docker: DockerConfig | None = None
    env: dict[str, str] = Field(default_factory=dict)
    pre_commands: list[str] = Field(default_factory=list)
    post_commands: list[str] = Field(default_factory=list)
    timeout: int | None = None  # seconds
    working_dir: str | None = None

    @model_validator(mode="after")
    def _resolve_working_dir(self) -> "JobConfig":
        if self.working_dir is None and self.repo and self.repo.clone_dir:
            self.working_dir = self.repo.clone_dir
        return self


class JobRunnerConfig(BaseModel):
    """Top-level configuration that can bundle hosts and jobs together."""

    hosts: dict[str, HostConfig] = Field(default_factory=dict)
    jobs: list[JobConfig] = Field(default_factory=list)
    defaults: dict[str, Any] = Field(default_factory=dict)
    config_dir: Path | None = None
