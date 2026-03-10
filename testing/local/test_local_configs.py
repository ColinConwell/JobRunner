"""Integration tests using local config files that point to real resources.

These tests validate that config files for real infrastructure (DGX Spark,
GCloud/coco, AWS, CSAIL/coats) parse correctly and produce the expected
host/job model structures. They do NOT connect to remote hosts.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from jobrunner.config.loader import load_config, load_host_profile
from jobrunner.config.models import BackendType, RunnerType

LOCAL_CONFIGS = Path(__file__).parent / "configs"
LOCAL_HOSTS = LOCAL_CONFIGS / "hosts"
LOCAL_JOBS = LOCAL_CONFIGS / "jobs"


def _skip_if_missing(path: Path):
    if not path.exists():
        pytest.skip(f"Local config not found: {path}")


# ---------------------------------------------------------------------------
# Host profile loading
# ---------------------------------------------------------------------------


class TestSparkHostConfig:
    def test_loads(self):
        path = LOCAL_HOSTS / "spark.yaml"
        _skip_if_missing(path)
        host = load_host_profile("spark", config_dir=LOCAL_CONFIGS)
        assert host.name == "spark"
        assert host.hostname == "dgx-spark-coquito"
        assert host.user == "colinconwell"
        assert host.backend == BackendType.SSH

    def test_resources(self):
        path = LOCAL_HOSTS / "spark.yaml"
        _skip_if_missing(path)
        host = load_host_profile("spark", config_dir=LOCAL_CONFIGS)
        assert host.resources.gpu_type == "gb10"
        assert host.resources.gpus == 1
        assert host.resources.cpus == 12

    def test_ssh_config(self):
        path = LOCAL_HOSTS / "spark.yaml"
        _skip_if_missing(path)
        host = load_host_profile("spark", config_dir=LOCAL_CONFIGS)
        assert host.ssh.port == 22
        assert "nvsync.key" in (host.ssh.identity_file or "")

    def test_docker_enabled(self):
        path = LOCAL_HOSTS / "spark.yaml"
        _skip_if_missing(path)
        host = load_host_profile("spark", config_dir=LOCAL_CONFIGS)
        assert host.docker.enabled is True
        assert host.docker.gpu_passthrough is True

    def test_installs(self):
        path = LOCAL_HOSTS / "spark.yaml"
        _skip_if_missing(path)
        host = load_host_profile("spark", config_dir=LOCAL_CONFIGS)
        assert len(host.installs) >= 1
        assert host.installs[0].method.value == "apt"


class TestSparkAtHostConfig:
    def test_loads(self):
        path = LOCAL_HOSTS / "spark-at.yaml"
        _skip_if_missing(path)
        host = load_host_profile("spark-at", config_dir=LOCAL_CONFIGS)
        assert host.name == "spark-at"
        assert host.user == "coquito"
        assert host.hostname == "dgx-spark-coquito"


class TestGCloudCocoHostConfig:
    def test_loads(self):
        path = LOCAL_HOSTS / "gcloud-coco.yaml"
        _skip_if_missing(path)
        host = load_host_profile("gcloud-coco", config_dir=LOCAL_CONFIGS)
        assert host.name == "gcloud-coco"
        assert host.backend == BackendType.GCLOUD
        assert host.user == "coco"

    def test_project(self):
        path = LOCAL_HOSTS / "gcloud-coco.yaml"
        _skip_if_missing(path)
        host = load_host_profile("gcloud-coco", config_dir=LOCAL_CONFIGS)
        assert host.project == "dauntless-graph-424219-n6"

    def test_resources(self):
        path = LOCAL_HOSTS / "gcloud-coco.yaml"
        _skip_if_missing(path)
        host = load_host_profile("gcloud-coco", config_dir=LOCAL_CONFIGS)
        assert host.resources.machine_type == "g2-standard-4"
        assert host.resources.gpu_type == "nvidia-l4"
        assert host.resources.zone == "us-central1-a"
        assert host.resources.disk_size_gb == 200

    def test_metadata_buckets(self):
        path = LOCAL_HOSTS / "gcloud-coco.yaml"
        _skip_if_missing(path)
        host = load_host_profile("gcloud-coco", config_dir=LOCAL_CONFIGS)
        assert host.metadata.get("dataset_bucket") == "after-thought-shared-datasets"
        assert host.metadata.get("checkpoints_bucket") == "after-thought-shared-checkpoints"


class TestAWSCocoHostConfig:
    def test_loads(self):
        path = LOCAL_HOSTS / "aws-coco.yaml"
        _skip_if_missing(path)
        host = load_host_profile("aws-coco", config_dir=LOCAL_CONFIGS)
        assert host.name == "aws-coco"
        assert host.user == "coco"

    def test_metadata(self):
        path = LOCAL_HOSTS / "aws-coco.yaml"
        _skip_if_missing(path)
        host = load_host_profile("aws-coco", config_dir=LOCAL_CONFIGS)
        assert host.metadata.get("cloud_provider") == "aws"
        assert "us-east-1" in host.metadata.get("aws_regions", "")


class TestCoatsHostConfig:
    def test_loads(self):
        path = LOCAL_HOSTS / "coats.yaml"
        _skip_if_missing(path)
        host = load_host_profile("coats", config_dir=LOCAL_CONFIGS)
        assert host.name == "coats"
        assert host.hostname == "coats.csail.mit.edu"
        assert host.user == "colinconwell"

    def test_proxy_jump(self):
        path = LOCAL_HOSTS / "coats.yaml"
        _skip_if_missing(path)
        host = load_host_profile("coats", config_dir=LOCAL_CONFIGS)
        assert host.ssh.proxy_jump == "jump.csail.mit.edu"
        assert host.ssh.forward_agent is True

    def test_gssapi_options(self):
        path = LOCAL_HOSTS / "coats.yaml"
        _skip_if_missing(path)
        host = load_host_profile("coats", config_dir=LOCAL_CONFIGS)
        assert host.ssh.options.get("GSSAPIAuthentication") == "yes"

    def test_sub_hosts_metadata(self):
        path = LOCAL_HOSTS / "coats.yaml"
        _skip_if_missing(path)
        host = load_host_profile("coats", config_dir=LOCAL_CONFIGS)
        sub_hosts = host.metadata.get("sub_hosts", [])
        assert "coats.csail.mit.edu" in sub_hosts
        assert "manitoulin.csail.mit.edu" in sub_hosts


class TestDauntlessHostConfig:
    def test_loads(self):
        path = LOCAL_HOSTS / "dauntless.yaml"
        _skip_if_missing(path)
        host = load_host_profile("dauntless", config_dir=LOCAL_CONFIGS)
        assert host.name == "dauntless"
        assert host.hostname == "34.44.182.184"
        assert host.user == "coco"
        assert "dauntless" in (host.ssh.identity_file or "")


# ---------------------------------------------------------------------------
# Job config loading
# ---------------------------------------------------------------------------


class TestSparkTrainingJobConfig:
    def test_loads(self):
        path = LOCAL_JOBS / "spark_training.yaml"
        _skip_if_missing(path)
        job, host = load_config(path)
        assert job.name == "spark-training-test"
        assert job.host == "spark"
        assert host.hostname == "dgx-spark-coquito"

    def test_runner_type(self):
        path = LOCAL_JOBS / "spark_training.yaml"
        _skip_if_missing(path)
        job, _ = load_config(path)
        assert job.runner.type == RunnerType.TRAINING
        assert job.runner.framework == "pytorch"
        assert job.runner.entrypoint == "train.py"

    def test_repo(self):
        path = LOCAL_JOBS / "spark_training.yaml"
        _skip_if_missing(path)
        job, _ = load_config(path)
        assert job.repo is not None
        assert "arc-models" in job.repo.url

    def test_pre_commands(self):
        path = LOCAL_JOBS / "spark_training.yaml"
        _skip_if_missing(path)
        job, _ = load_config(path)
        assert len(job.pre_commands) >= 1
        assert any("pip install" in cmd for cmd in job.pre_commands)


class TestGCloudScriptJobConfig:
    def test_loads(self):
        path = LOCAL_JOBS / "gcloud_script.yaml"
        _skip_if_missing(path)
        job, host = load_config(path)
        assert job.name == "gcloud-script-test"
        assert host.backend == BackendType.GCLOUD

    def test_docker(self):
        path = LOCAL_JOBS / "gcloud_script.yaml"
        _skip_if_missing(path)
        job, _ = load_config(path)
        assert job.docker is not None
        assert job.docker.enabled is True
        assert "pytorch" in (job.docker.image or "")


class TestCoatsNotebookJobConfig:
    def test_loads(self):
        path = LOCAL_JOBS / "coats_notebook.yaml"
        _skip_if_missing(path)
        job, host = load_config(path)
        assert job.name == "coats-notebook-test"
        assert host.ssh.proxy_jump == "jump.csail.mit.edu"

    def test_runner_type(self):
        path = LOCAL_JOBS / "coats_notebook.yaml"
        _skip_if_missing(path)
        job, _ = load_config(path)
        assert job.runner.type == RunnerType.NOTEBOOK
        assert job.runner.kernel == "python3"
        assert job.runner.entrypoint == "analysis.ipynb"


# ---------------------------------------------------------------------------
# Cross-cutting: all local host configs parse without errors
# ---------------------------------------------------------------------------


class TestAllLocalHostsParse:
    @pytest.fixture(params=[
        "spark", "spark-at", "gcloud-coco", "aws-coco", "coats", "dauntless",
    ])
    def host_name(self, request):
        return request.param

    def test_parses_cleanly(self, host_name):
        path = LOCAL_HOSTS / f"{host_name}.yaml"
        _skip_if_missing(path)
        host = load_host_profile(host_name, config_dir=LOCAL_CONFIGS)
        assert host.name == host_name
        assert host.hostname is not None
        assert host.user


class TestAllLocalJobsParse:
    @pytest.fixture(params=["spark_training", "gcloud_script", "coats_notebook"])
    def job_name(self, request):
        return request.param

    def test_parses_cleanly(self, job_name):
        path = LOCAL_JOBS / f"{job_name}.yaml"
        _skip_if_missing(path)
        job, host = load_config(path)
        assert job.name
        assert host.name
