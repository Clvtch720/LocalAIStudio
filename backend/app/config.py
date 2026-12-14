"""Small dependency-free .env loader for local desktop deployments.

The project root .env is loaded before service modules read engine URLs and
launch settings. Existing process environment variables always take priority.
"""
from __future__ import annotations

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _unquote(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        return value[1:-1]
    return value


def load_project_env() -> Path | None:
    candidates = (PROJECT_ROOT / ".env", PROJECT_ROOT / "backend" / ".env")
    loaded = None
    for env_file in candidates:
        if not env_file.is_file():
            continue
        loaded = env_file
        try:
            lines = env_file.read_text(encoding="utf-8-sig").splitlines()
        except OSError:
            continue
        for raw_line in lines:
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("export "):
                line = line[7:].lstrip()
            if "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            if not key or not all(ch.isalnum() or ch == "_" for ch in key):
                continue
            value = value.strip()
            # Strip unquoted inline comments; preserve # inside quoted values.
            if value and value[0] not in {"'", '"'} and " #" in value:
                value = value.split(" #", 1)[0].rstrip()
            os.environ.setdefault(key, _unquote(value))
    return loaded


LOADED_ENV_FILE = load_project_env()
