"""JobRunner CLI entry point."""

from __future__ import annotations

import typer
from rich.console import Console

from jobrunner.cli.commands import init, list_cmd, run, status

console = Console()

app = typer.Typer(
    name="jobrunner",
    help="Configuration-driven job execution on remote compute.",
    no_args_is_help=True,
)

app.command("run", help="Run a job from a config file.")(run.run_job)
app.add_typer(list_cmd.app, name="list", help="List available hosts and jobs.")
app.command("status", help="Check status of remote hosts.")(status.check_status)
app.command("init", help="Scaffold a new job config.")(init.init_config)


@app.callback()
def main(
    verbose: int = typer.Option(0, "--verbose", "-v", count=True, help="Increase verbosity."),
) -> None:
    from jobrunner.utils.logging import setup_logging

    setup_logging(verbose)


if __name__ == "__main__":
    app()
