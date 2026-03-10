"""``jobrunner init`` command -- scaffold a new job config."""

from __future__ import annotations

from pathlib import Path

import typer
import yaml
from rich.console import Console

app = typer.Typer(no_args_is_help=True)
console = Console()

_TEMPLATE = {
    "name": "my-job",
    "host": "spark",
    "repo": {
        "url": "git@github.com:user/repo.git",
        "branch": "main",
        "clone_dir": "~/projects/repo",
    },
    "docker": {
        "enabled": False,
        "image": "nvcr.io/nvidia/pytorch:24.03-py3",
        "gpu_passthrough": True,
        "volumes": [],
    },
    "runner": {
        "type": "script",
        "entrypoint": "main.py",
        "args": {},
    },
    "env": {},
    "pre_commands": [],
    "post_commands": [],
}


@app.callback(invoke_without_command=True)
def init_config(
    output: Path = typer.Argument("job.yaml", help="Output file path for the new config."),
    host: str = typer.Option("spark", "--host", "-h", help="Default host to use."),
    name: str = typer.Option("my-job", "--name", "-n", help="Job name."),
) -> None:
    """Generate a starter job config file."""
    template = dict(_TEMPLATE)
    template["name"] = name
    template["host"] = host

    output.parent.mkdir(parents=True, exist_ok=True)
    with open(output, "w") as f:
        yaml.dump(template, f, default_flow_style=False, sort_keys=False)

    console.print(f"[green]Created job config:[/green] {output}")
