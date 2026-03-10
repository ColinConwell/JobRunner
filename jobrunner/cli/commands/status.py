"""``jobrunner status`` command."""

from __future__ import annotations

import typer
from rich.console import Console
from rich.table import Table

console = Console()


def check_status(
    host: str = typer.Argument(None, help="Host name to check. Omit to check all built-in hosts."),
) -> None:
    """Check connectivity and resource status of remote hosts."""
    from pathlib import Path as _Path

    from jobrunner.backends.base import get_backend
    from jobrunner.config.defaults import DEFAULT_PROFILES
    from jobrunner.config.loader import load_host_profile

    import jobrunner.backends.gcloud  # noqa: F401
    import jobrunner.backends.ssh  # noqa: F401

    targets = {}
    if host:
        try:
            targets[host] = load_host_profile(host)
        except FileNotFoundError:
            console.print(f"[red]Unknown host: {host}[/red]")
            raise typer.Exit(code=1)
    else:
        devops_hosts = _Path.cwd() / "devops" / "hosts"
        if devops_hosts.exists():
            for f in sorted(devops_hosts.glob("*.yaml")) + sorted(devops_hosts.glob("*.yml")):
                try:
                    targets[f.stem] = load_host_profile(f.stem)
                except Exception:
                    pass
        if not targets:
            targets = dict(DEFAULT_PROFILES)

    table = Table(title="Host Status")
    table.add_column("Host", style="bold")
    table.add_column("Backend")
    table.add_column("Status")
    table.add_column("Info")

    for name, profile in targets.items():
        try:
            backend_cls = get_backend(profile.backend.value)
            backend = backend_cls(profile)
            backend.connect()
            result = backend.execute("hostname && uname -m")
            backend.disconnect()
            info = result.stdout.strip().replace("\n", " | ") if result.ok else result.stderr[:60]
            status_str = "[green]connected[/green]" if result.ok else "[yellow]degraded[/yellow]"
        except Exception as exc:
            status_str = "[red]unreachable[/red]"
            info = str(exc)[:80]

        table.add_row(name, profile.backend.value, status_str, info)

    console.print(table)
