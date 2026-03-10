"""Tests for SSH config parser."""

from __future__ import annotations

from pathlib import Path

import pytest

from jobrunner.utils.ssh import discover_hosts, parse_ssh_config, ssh_hosts_to_profiles


@pytest.fixture
def sample_ssh_config(tmp_path: Path) -> Path:
    config = tmp_path / "config"
    config.write_text(
        """\
Host *
    AddKeysToAgent yes
    ServerAliveInterval 60

Host myserver
    HostName 10.0.0.1
    User admin
    Port 2222
    IdentityFile ~/.ssh/id_rsa

Host bastion-host
    HostName bastion.example.com
    User jump
    ForwardAgent yes

Host internal
    HostName 192.168.1.100
    User dev
    ProxyJump bastion-host

Host git@github.com
    ForwardAgent yes
    IdentityFile ~/.ssh/github

Host *.example.com
    User default
"""
    )
    return config


class TestParseSSHConfig:
    def test_parses_hosts(self, sample_ssh_config: Path):
        hosts = parse_ssh_config(sample_ssh_config)
        assert "myserver" in hosts
        assert "bastion-host" in hosts
        assert "internal" in hosts
        assert "*" in hosts

    def test_host_values(self, sample_ssh_config: Path):
        hosts = parse_ssh_config(sample_ssh_config)
        assert hosts["myserver"]["HostName"] == "10.0.0.1"
        assert hosts["myserver"]["User"] == "admin"
        assert hosts["myserver"]["Port"] == "2222"

    def test_wildcard(self, sample_ssh_config: Path):
        hosts = parse_ssh_config(sample_ssh_config)
        assert "AddKeysToAgent" in hosts["*"]

    def test_missing_file_returns_empty(self, tmp_path: Path):
        result = parse_ssh_config(tmp_path / "nonexistent")
        assert result == {}


class TestSSHHostsToProfiles:
    def test_converts_to_host_configs(self, sample_ssh_config: Path):
        profiles = ssh_hosts_to_profiles(sample_ssh_config)
        assert "myserver" in profiles
        assert profiles["myserver"].hostname == "10.0.0.1"
        assert profiles["myserver"].user == "admin"
        assert profiles["myserver"].ssh.port == 2222

    def test_skips_wildcards(self, sample_ssh_config: Path):
        profiles = ssh_hosts_to_profiles(sample_ssh_config)
        assert "*" not in profiles

    def test_skips_patterns(self, sample_ssh_config: Path):
        profiles = ssh_hosts_to_profiles(sample_ssh_config)
        assert "*.example.com" not in profiles

    def test_skips_email_hosts(self, sample_ssh_config: Path):
        profiles = ssh_hosts_to_profiles(sample_ssh_config)
        assert "git@github.com" not in profiles

    def test_proxy_jump(self, sample_ssh_config: Path):
        profiles = ssh_hosts_to_profiles(sample_ssh_config)
        assert profiles["internal"].ssh.proxy_jump == "bastion-host"

    def test_forward_agent(self, sample_ssh_config: Path):
        profiles = ssh_hosts_to_profiles(sample_ssh_config)
        assert profiles["bastion-host"].ssh.forward_agent is True


class TestDiscoverHosts:
    def test_returns_sorted_names(self, sample_ssh_config: Path):
        hosts = discover_hosts(sample_ssh_config)
        assert hosts == sorted(hosts)
        assert "myserver" in hosts
        assert "*" not in hosts


class TestIncludeDirective:
    def test_include_file(self, tmp_path: Path):
        included = tmp_path / "extra_config"
        included.write_text(
            """\
Host included-host
    HostName 172.16.0.1
    User incuser
"""
        )
        main = tmp_path / "config"
        main.write_text(f"Include {included}\n\nHost main-host\n    HostName 1.2.3.4\n    User mainuser\n")

        hosts = parse_ssh_config(main)
        assert "included-host" in hosts
        assert "main-host" in hosts
        assert hosts["included-host"]["HostName"] == "172.16.0.1"
