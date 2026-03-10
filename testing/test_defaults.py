"""Tests for built-in default host profiles."""

from __future__ import annotations

from jobrunner.config.defaults import DEFAULT_PROFILES, get_default_profile
from jobrunner.config.models import BackendType


class TestDefaultProfiles:
    def test_ssh_template(self):
        p = get_default_profile("ssh-template")
        assert p is not None
        assert p.name == "ssh-template"
        assert p.hostname == "remote-host.local"
        assert p.user == "developer"
        assert p.backend == BackendType.SSH
        assert p.resources.gpus == 1
        assert p.docker.enabled is True
        assert p.docker.gpu_passthrough is True

    def test_gcloud_template(self):
        p = get_default_profile("gcloud-template")
        assert p is not None
        assert p.backend == BackendType.GCLOUD
        assert p.project == "my-gcp-project-id"
        assert p.resources.machine_type == "g2-standard-4"
        assert p.resources.gpu_type == "nvidia-l4"

    def test_cluster_template(self):
        p = get_default_profile("cluster-template")
        assert p is not None
        assert p.hostname == "login-node.example.edu"
        assert p.ssh.proxy_jump == "jump.example.edu"
        assert p.ssh.forward_agent is True

    def test_unknown_returns_none(self):
        assert get_default_profile("nonexistent") is None

    def test_all_profiles_registered(self):
        assert "ssh-template" in DEFAULT_PROFILES
        assert "gcloud-template" in DEFAULT_PROFILES
        assert "cluster-template" in DEFAULT_PROFILES
        assert len(DEFAULT_PROFILES) == 3
