"""Built-in default host profiles."""

from __future__ import annotations

from jobrunner.config.models import (
    BackendType,
    DockerConfig,
    HostConfig,
    ResourceConfig,
    SSHConfig,
)

SPARK_PROFILE = HostConfig(
    name="spark",
    hostname="dgx-spark-coquito",
    user="colinconwell",
    backend=BackendType.SSH,
    ssh=SSHConfig(
        identity_file="~/Library/Application Support/NVIDIA/Sync/config/nvsync.key",
        port=22,
    ),
    resources=ResourceConfig(
        gpu_type="gb10",
        gpus=1,
        cpus=12,
        memory="128GB",
    ),
    docker=DockerConfig(enabled=True, gpu_passthrough=True),
)

GCLOUD_PROFILE = HostConfig(
    name="gcloud",
    hostname="",
    user="coco",
    backend=BackendType.GCLOUD,
    ssh=SSHConfig(
        identity_file="~/.ssh/authkeys/gcloud",
    ),
    resources=ResourceConfig(
        machine_type="g2-standard-4",
        gpu_type="nvidia-l4",
        gpus=1,
        zone="us-central1-a",
    ),
    project="dauntless-graph-424219-n6",
    docker=DockerConfig(enabled=True, gpu_passthrough=True),
)

CSAIL_PROFILE = HostConfig(
    name="csail",
    hostname="coats.csail.mit.edu",
    user="colinconwell",
    backend=BackendType.SSH,
    ssh=SSHConfig(
        proxy_jump="jump.csail.mit.edu",
        forward_agent=True,
        options={"GSSAPIAuthentication": "yes", "GSSAPIDelegateCredentials": "yes"},
    ),
)

DEFAULT_PROFILES: dict[str, HostConfig] = {
    "spark": SPARK_PROFILE,
    "gcloud": GCLOUD_PROFILE,
    "csail": CSAIL_PROFILE,
}


def get_default_profile(name: str) -> HostConfig | None:
    return DEFAULT_PROFILES.get(name)
