"""Built-in default host profiles.

These are generic templates, not tied to any specific user or infrastructure.
For real host profiles, create YAML files in devops/hosts/ (gitignored).
"""

from __future__ import annotations

from jobrunner.config.models import (
    BackendType,
    DockerConfig,
    HostConfig,
    ResourceConfig,
    SSHConfig,
)

SSH_TEMPLATE = HostConfig(
    name="ssh-template",
    hostname="remote-host.local",
    user="developer",
    backend=BackendType.SSH,
    ssh=SSHConfig(
        identity_file="~/.ssh/id_ed25519",
        port=22,
    ),
    resources=ResourceConfig(
        gpu_type="nvidia-a100",
        gpus=1,
        cpus=16,
        memory="64GB",
    ),
    docker=DockerConfig(enabled=True, gpu_passthrough=True),
)

GCLOUD_TEMPLATE = HostConfig(
    name="gcloud-template",
    hostname="",
    user="developer",
    backend=BackendType.GCLOUD,
    ssh=SSHConfig(
        identity_file="~/.ssh/id_gcloud",
    ),
    resources=ResourceConfig(
        machine_type="g2-standard-4",
        gpu_type="nvidia-l4",
        gpus=1,
        zone="us-central1-a",
    ),
    project="my-gcp-project-id",
    docker=DockerConfig(enabled=True, gpu_passthrough=True),
)

CLUSTER_TEMPLATE = HostConfig(
    name="cluster-template",
    hostname="login-node.example.edu",
    user="developer",
    backend=BackendType.SSH,
    ssh=SSHConfig(
        proxy_jump="jump.example.edu",
        forward_agent=True,
        options={"GSSAPIAuthentication": "yes", "GSSAPIDelegateCredentials": "yes"},
    ),
)

DEFAULT_PROFILES: dict[str, HostConfig] = {
    "ssh-template": SSH_TEMPLATE,
    "gcloud-template": GCLOUD_TEMPLATE,
    "cluster-template": CLUSTER_TEMPLATE,
}


def get_default_profile(name: str) -> HostConfig | None:
    return DEFAULT_PROFILES.get(name)
