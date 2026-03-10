"""Tests for built-in default host profiles."""

from __future__ import annotations

from jobrunner.config.defaults import DEFAULT_PROFILES, get_default_profile
from jobrunner.config.models import BackendType


class TestDefaultProfiles:
    def test_spark_profile(self):
        p = get_default_profile("spark")
        assert p is not None
        assert p.name == "spark"
        assert p.hostname == "dgx-spark-coquito"
        assert p.user == "colinconwell"
        assert p.backend == BackendType.SSH
        assert p.resources.gpu_type == "gb10"
        assert p.resources.gpus == 1
        assert p.docker.enabled is True
        assert p.docker.gpu_passthrough is True

    def test_gcloud_profile(self):
        p = get_default_profile("gcloud")
        assert p is not None
        assert p.backend == BackendType.GCLOUD
        assert p.project == "dauntless-graph-424219-n6"
        assert p.resources.machine_type == "g2-standard-4"
        assert p.resources.gpu_type == "nvidia-l4"

    def test_csail_profile(self):
        p = get_default_profile("csail")
        assert p is not None
        assert p.hostname == "coats.csail.mit.edu"
        assert p.ssh.proxy_jump == "jump.csail.mit.edu"
        assert p.ssh.forward_agent is True

    def test_unknown_returns_none(self):
        assert get_default_profile("nonexistent") is None

    def test_all_profiles_registered(self):
        assert "spark" in DEFAULT_PROFILES
        assert "gcloud" in DEFAULT_PROFILES
        assert "csail" in DEFAULT_PROFILES
        assert len(DEFAULT_PROFILES) == 3
