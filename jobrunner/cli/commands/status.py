"""``jobrunner status`` command."""

from __future__ import annotations

import typer
from rich.console import Console
from rich.table import Table

app = typer.Typer(no_args_is_help=False)
console = Console()


@app.callback(invoke_without_command=True)
def check_status(
    host: str = typer.Argument(None, help="Host name to check. Omit to check all built-in hosts."),
) -> None:
    """Check connectivity and resource status of remote hosts."""
    from jobrunner.config.defaults import DEFAULT_PROFILES
    from jobrunner.backends.base import get_backend

    # Import backends so they register
    import jobrunner.backends.ssh  # noqa: F401
    import jobrunner.backends.gcloud  # noqa: F401

    targets = {}
    if host:
        if host in DEFAULT_PROFILES:
            targets[host] = DEFAULT_PROFILES[host]
        else:
            console.print(f"[red]Unknown host: {host}[/red]")
            raise typer.Exit(code=1)
    else:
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
