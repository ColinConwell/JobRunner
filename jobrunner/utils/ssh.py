"""Parse ~/.ssh/config and convert entries into HostConfig profiles."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

from jobrunner.config.models import BackendType, HostConfig, SSHConfig


def _expand_path(p: str) -> str:
    return os.path.expanduser(p.strip('"').strip("'"))


def parse_ssh_config(path: str | Path | None = None) -> dict[str, dict[str, Any]]:
    """Parse an OpenSSH config file into a dict of host -> settings.

    Returns raw key/value mappings per host block.  Wildcard hosts (*) are
    stored under the key ``"*"`` and can be used as defaults.
    """
    path = Path(path) if path else Path.home() / ".ssh" / "config"
    if not path.exists():
        return {}

    hosts: dict[str, dict[str, Any]] = {}
    current_hosts: list[str] = []

    for raw_line in path.read_text().splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue

        # Handle Include directives
        include_match = re.match(r"^Include\s+(.+)$", line, re.IGNORECASE)
        if include_match:
            include_path = Path(_expand_path(include_match.group(1)))
            if include_path.exists():
                included = parse_ssh_config(include_path)
                for host, settings in included.items():
                    hosts.setdefault(host, {}).update(settings)
            continue

        host_match = re.match(r"^Host\s+(.+)$", line, re.IGNORECASE)
        if host_match:
            current_hosts = host_match.group(1).split()
            for h in current_hosts:
                hosts.setdefault(h, {})
            continue

        kv_match = re.match(r"^(\w+)\s+(.+)$", line)
        if kv_match and current_hosts:
            key, value = kv_match.group(1), kv_match.group(2).strip()
            for h in current_hosts:
                hosts[h][key] = value

    return hosts


def ssh_hosts_to_profiles(
    path: str | Path | None = None,
    skip_wildcards: bool = True,
    skip_patterns: bool = True,
) -> dict[str, HostConfig]:
    """Convert parsed SSH config entries into HostConfig profiles.

    Skips wildcard (``*``) entries and pattern-based hosts (containing ``*``,
    ``?``, or ``!``) unless told otherwise.
    """
    raw = parse_ssh_config(path)
    wildcard_defaults = raw.get("*", {})
    profiles: dict[str, HostConfig] = {}

    for host, settings in raw.items():
        if host == "*" and skip_wildcards:
            continue
        if skip_patterns and any(c in host for c in ("*", "?", "!")):
            continue
        if host.startswith("git@") or "@" in host:
            continue

        merged = {**wildcard_defaults, **settings}
        hostname = merged.get("HostName", merged.get("Hostname", host))
        user = merged.get("User", os.environ.get("USER", ""))
        port = int(merged.get("Port", 22))
        identity_file = merged.get("IdentityFile")

        ssh_cfg = SSHConfig(
            identity_file=_expand_path(identity_file) if identity_file else None,
            port=port,
            proxy_jump=merged.get("ProxyJump"),
            forward_agent=merged.get("ForwardAgent", "").lower() == "yes",
            options={
                k: v
                for k, v in merged.items()
                if k
                not in {
                    "HostName",
                    "Hostname",
                    "User",
                    "Port",
                    "IdentityFile",
                    "ProxyJump",
                    "ForwardAgent",
                }
            },
        )

        profiles[host] = HostConfig(
            name=host,
            hostname=hostname,
            user=user,
            backend=BackendType.SSH,
            ssh=ssh_cfg,
        )

    return profiles


def discover_hosts(path: str | Path | None = None) -> list[str]:
    """Return a sorted list of concrete host names from SSH config."""
    return sorted(ssh_hosts_to_profiles(path).keys())
