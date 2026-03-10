"""Jinja2 config templating utilities."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, StrictUndefined


def render_template(
    template_path: str | Path,
    context: dict[str, Any] | None = None,
) -> str:
    """Render a Jinja2 template file with the given context.

    Environment variables are automatically available as ``env.<NAME>``.
    """
    path = Path(template_path)
    env = Environment(
        loader=FileSystemLoader(str(path.parent)),
        undefined=StrictUndefined,
        keep_trailing_newline=True,
    )
    template = env.get_template(path.name)

    ctx: dict[str, Any] = {"env": dict(os.environ)}
    if context:
        ctx.update(context)

    return template.render(ctx)
