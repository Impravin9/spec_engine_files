"""Launch a renderer script as a subprocess."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


class EngineRunError(RuntimeError):
    """Raised when a renderer cannot be launched."""


def project_root() -> Path:
    return Path(__file__).resolve().parents[1]


def run_engine(renderer: str, args: list[str]) -> int:
    root = project_root()
    script = root / renderer
    if not script.is_file():
        raise EngineRunError(f"renderer not found: {script}")
    env = dict(os.environ)
    env["PYTHONPATH"] = str(root) + os.pathsep + env.get("PYTHONPATH", "")
    env.setdefault("PYTHONIOENCODING", "utf-8")
    try:
        return subprocess.call([sys.executable, str(script), *args], cwd=str(Path.cwd()), env=env)
    except OSError as exc:
        raise EngineRunError(f"could not start {renderer}: {exc}") from exc
