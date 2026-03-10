"""Config file discovery, parsing, merging, and validation."""

from __future__ import annotations

import importlib.util
import os
import re
import sys
from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from jobrunner.config.defaults import DEFAULT_PROFILES
from jobrunner.config.models import HostConfig, JobConfig, JobRunnerConfig

_SEARCH_PATHS: list[Path] = [
    Path.cwd() / "devops",
    Path.cwd() / "configs",
    Path.cwd(),
    Path.home() / ".config" / "jobrunner",
]

if "JOBRUNNER_CONFIG_DIR" in os.environ:
    _SEARCH_PATHS.insert(0, Path(os.environ["JOBRUNNER_CONFIG_DIR"]))


def _env_substitute(value: str) -> str:
    """Replace ${VAR} and $VAR references with environment variable values."""

    def _replace(match: re.Match) -> str:
        var = match.group(1) or match.group(2)
        return os.environ.get(var, match.group(0))

    return re.sub(r"\$\{(\w+)\}|\$(\w+)", _replace, value)


def _walk_env_substitute(obj: Any) -> Any:
    """Recursively substitute env vars in strings throughout a data structure."""
    if isinstance(obj, str):
        return _env_substitute(obj)
    if isinstance(obj, dict):
        return {k: _walk_env_substitute(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_walk_env_substitute(v) for v in obj]
    return obj


def _load_yaml(path: Path) -> dict[str, Any]:
    with open(path) as f:
        data = yaml.safe_load(f) or {}
    return _walk_env_substitute(data)


def _load_toml(path: Path) -> dict[str, Any]:
    if sys.version_info >= (3, 11):
        import tomllib
    else:
        try:
            import tomllib  # type: ignore[import]
        except ImportError:
            import tomli as tomllib  # type: ignore[import,no-redef]

    with open(path, "rb") as f:
        data = tomllib.load(f)
    return _walk_env_substitute(data)


def _load_python(path: Path) -> dict[str, Any]:
    """Import a .py config file and extract its CONFIG dict or callable."""
    spec = importlib.util.spec_from_file_location("_jobrunner_user_config", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load Python config from {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    if hasattr(mod, "CONFIG"):
        return mod.CONFIG if isinstance(mod.CONFIG, dict) else mod.CONFIG.model_dump()
    if hasattr(mod, "get_config"):
        result = mod.get_config()
        return result if isinstance(result, dict) else result.model_dump()
    raise ValueError(f"Python config {path} must define CONFIG or get_config()")


def _load_file(path: Path) -> dict[str, Any]:
    suffix = path.suffix.lower()
    if suffix in (".yaml", ".yml"):
        return _load_yaml(path)
    if suffix == ".toml":
        return _load_toml(path)
    if suffix == ".py":
        return _load_python(path)
    raise ValueError(f"Unsupported config format: {suffix}")


def _deep_merge(base: dict, override: dict) -> dict:
    """Recursively merge override into base, with override taking precedence."""
    merged = dict(base)
    for key, value in override.items():
        if key in merged and isinstance(merged[key], dict) and isinstance(value, dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def _find_file(name: str, subdirectory: str = "") -> Path | None:
    """Search for a config file by name across known search paths."""
    suffixes = [".yaml", ".yml", ".toml", ".py"]
    for search_dir in _SEARCH_PATHS:
        base = search_dir / subdirectory if subdirectory else search_dir
        for suffix in suffixes:
            candidate = base / f"{name}{suffix}" if not name.endswith(suffix) else base / name
            if candidate.exists():
                return candidate
    return None


def load_host_profile(name: str, config_dir: Path | None = None) -> HostConfig:
    """Load a host profile by name -- file-based or built-in default."""
    if config_dir:
        for suffix in (".yaml", ".yml", ".toml"):
            candidate = config_dir / "hosts" / f"{name}{suffix}"
            if candidate.exists():
                data = _load_file(candidate)
                data.setdefault("name", name)
                return HostConfig.model_validate(data)

    path = _find_file(name, subdirectory="hosts")
    if path:
        data = _load_file(path)
        data.setdefault("name", name)
        return HostConfig.model_validate(data)

    if name in DEFAULT_PROFILES:
        return DEFAULT_PROFILES[name].model_copy()

    raise FileNotFoundError(
        f"Host profile '{name}' not found in search paths or built-in defaults."
    )


def load_config(path: str | Path) -> tuple[JobConfig, HostConfig]:
    """Load a job config file, resolve its host, and return validated models."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")

    data = _load_file(path)
    job = JobConfig.model_validate(data)

    config_dir = path.parent.parent if path.parent.name == "jobs" else path.parent
    host = load_host_profile(job.host, config_dir=config_dir)

    if job.docker:
        host_docker_data = host.docker.model_dump(exclude_unset=True)
        job_docker_data = job.docker.model_dump(exclude_unset=True)
        merged_docker = _deep_merge(host_docker_data, job_docker_data)
        from jobrunner.config.models import DockerConfig

        job.docker = DockerConfig.model_validate(merged_docker)

    return job, host


def load_full_config(path: str | Path) -> JobRunnerConfig:
    """Load a complete JobRunnerConfig from a single YAML/TOML file."""
    path = Path(path)
    data = _load_file(path)
    return JobRunnerConfig.model_validate(data)
