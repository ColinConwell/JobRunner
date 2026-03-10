"""``jobrunner list`` command."""

from __future__ import annotations

from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

app = typer.Typer(no_args_is_help=True)
console = Console()


@app.command("hosts")
def list_hosts(
    ssh_config: Path = typer.Option(
        Path.home() / ".ssh" / "config",
        "--ssh-config",
        help="Path to SSH config file.",
    ),
    show_builtin: bool = typer.Option(True, "--builtin/--no-builtin", help="Show built-in profiles."),
) -> None:
    """List available remote hosts from SSH config and built-in profiles."""
    from jobrunner.utils.ssh import ssh_hosts_to_profiles
    from jobrunner.config.defaults import DEFAULT_PROFILES

    table = Table(title="Available Hosts")
    table.add_column("Name", style="bold")
    table.add_column("Hostname")
    table.add_column("User")
    table.add_column("Source")

    if show_builtin:
        for name, profile in DEFAULT_PROFILES.items():
            table.add_row(name, profile.hostname, profile.user, "built-in")

    ssh_profiles = ssh_hosts_to_profiles(ssh_config)
    for name, profile in sorted(ssh_profiles.items()):
        if name not in DEFAULT_PROFILES:
            table.add_row(name, profile.hostname, profile.user, "ssh-config")

    console.print(table)


@app.command("jobs")
def list_jobs(
    config_dir: Path = typer.Option(
        None,
        "--dir",
        help="Directory to search for job configs.",
    ),
) -> None:
    """List job config files in devops/jobs/ or configs/jobs/."""
    if config_dir is None:
        devops_jobs = Path.cwd() / "devops" / "jobs"
        config_dir = devops_jobs if devops_jobs.exists() else Path.cwd() / "configs" / "jobs"
    table = Table(title="Job Configs")
    table.add_column("File", style="bold")
    table.add_column("Name")
    table.add_column("Host")

    if not config_dir.exists():
        console.print(f"[yellow]No job configs directory at {config_dir}[/yellow]")
        return

    import yaml

    for path in sorted(config_dir.glob("*.yaml")) + sorted(config_dir.glob("*.yml")):
        try:
            with open(path) as f:
                data = yaml.safe_load(f) or {}
            table.add_row(path.name, data.get("name", "?"), data.get("host", "?"))
        except Exception:
            table.add_row(path.name, "?", "?")

    console.print(table)
