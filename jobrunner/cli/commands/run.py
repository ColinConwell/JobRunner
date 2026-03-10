"""``jobrunner run`` command."""

from __future__ import annotations

from pathlib import Path

import typer
from rich.console import Console

from jobrunner.utils.logging import get_logger

logger = get_logger("cli.run")
console = Console()

app = typer.Typer(no_args_is_help=True)


@app.callback(invoke_without_command=True)
def run_job(
    config: Path = typer.Argument(..., help="Path to the job config file."),
    dry_run: bool = typer.Option(False, "--dry-run", "-n", help="Show what would run without executing."),
    stream: bool = typer.Option(True, "--stream/--no-stream", help="Stream output in real time."),
) -> None:
    """Execute a job as defined in a config file."""
    from jobrunner.config.loader import load_config
    from jobrunner.backends.base import get_backend
    from jobrunner.provisioners.base import ProvisionerPipeline
    from jobrunner.provisioners.git import GitProvisioner
    from jobrunner.provisioners.docker import DockerProvisioner
    from jobrunner.provisioners.env import EnvProvisioner
    from jobrunner.provisioners.install import InstallProvisioner
    from jobrunner.runners.base import get_runner

    # Force-import runner modules so they register themselves
    import jobrunner.runners.script  # noqa: F401
    import jobrunner.runners.training  # noqa: F401
    import jobrunner.runners.docker  # noqa: F401
    import jobrunner.runners.notebook  # noqa: F401
    import jobrunner.runners.distributed  # noqa: F401

    job, host = load_config(config)

    console.print(f"[bold]Job:[/bold] {job.name}")
    console.print(f"[bold]Host:[/bold] {host.name} ({host.hostname})")
    console.print(f"[bold]Backend:[/bold] {host.backend.value}")
    console.print(f"[bold]Runner:[/bold] {job.runner.type.value}")

    if dry_run:
        console.print("\n[yellow]Dry run -- no commands will be executed.[/yellow]")
        if job.repo:
            console.print(f"  Would clone: {job.repo.url} -> {job.repo.clone_dir}")
        console.print(f"  Would run: {job.runner.entrypoint}")
        return

    backend_cls = get_backend(host.backend.value)
    backend = backend_cls(host)

    pipeline = ProvisionerPipeline([
        GitProvisioner(),
        InstallProvisioner(),
        EnvProvisioner(),
        DockerProvisioner(),
    ])

    runner_cls = get_runner(job.runner.type.value)
    runner = runner_cls()

    with backend:
        console.print("\n[bold blue]Provisioning...[/bold blue]")
        prov_results = pipeline.run(backend, job, host)
        for r in prov_results:
            status_str = "[green]OK[/green]" if r.ok else "[red]FAIL[/red]"
            console.print(f"  {status_str} {r.command[:80]}")

        console.print("\n[bold blue]Running job...[/bold blue]")
        result = runner.run(backend, job, host)

        if result.ok:
            console.print(f"\n[bold green]Job '{job.name}' completed successfully.[/bold green]")
        else:
            console.print(f"\n[bold red]Job '{job.name}' failed (exit {result.exit_code}).[/bold red]")
            if result.stderr:
                console.print(result.stderr)
            raise typer.Exit(code=result.exit_code)
