"""Presentation-only cinematic profile: no infographic layouts; text, order and timing untouched."""
from __future__ import annotations

_DROP = ("counter", "chart", "metric", "stat", "infographic")


def apply_cinematic_story_visuals(shots):
    out = []
    for s in shots:
        d = {k: v for k, v in s.items() if k not in _DROP}
        if d.get("layout") not in ("story", "title"):
            d["layout"] = "story"
        out.append(d)
    return out
