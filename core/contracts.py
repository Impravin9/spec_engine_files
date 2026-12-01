"""Shared plan validation/inspection (minimum contract: non-empty scenes[].text)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class PlanValidationError(ValueError):
    """Raised when a plan file is unusable."""


def _parse(path: str | Path) -> dict[str, Any]:
    p = Path(path)
    try:
        data = json.loads(p.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        raise PlanValidationError(f"plan not found: {p}") from None
    except json.JSONDecodeError as exc:
        raise PlanValidationError(f"invalid JSON in {p}: line {exc.lineno}, column {exc.colno}: {exc.msg}") from None
    if not isinstance(data, dict):
        raise PlanValidationError(f"{p}: top level must be a JSON object")
    scenes = data.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        raise PlanValidationError(f"{p}: 'scenes' must be a non-empty list")
    for i, s in enumerate(scenes, 1):
        if not isinstance(s, dict) or not str(s.get("text", "")).strip():
            raise PlanValidationError(f"{p}: scene {i} needs non-empty 'text'")
    return data


def load_json(path: str | Path) -> dict[str, Any]:
    """Load and validate a plan."""
    return _parse(path)


def inspect_plan(path: str | Path) -> dict[str, Any]:
    data = _parse(path)
    schema = "lego" if any(k in s for s in data["scenes"] for k in ("lego", "bricks", "narration")) else "modern"
    return {"schema": schema, "scene_count": len(data["scenes"]), "title": data.get("title") or "(untitled)"}
