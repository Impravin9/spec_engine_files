"""Variety audit of a shot plan."""
from __future__ import annotations


def audit(shots, theme, prev=None) -> dict:
    arch = {s.get("archetype") for s in shots}
    longest = max((s.get("duration", 0) for s in shots), default=0)
    same_theme = bool(prev and (prev.get("theme") or {}).get("palette") == theme.get("palette"))
    ok = len(arch) >= min(3, len(shots)) and longest <= 14 and not same_theme
    return {"pass": ok, "distinct_archetypes": len(arch), "max_segment_seconds": round(longest, 2),
            "theme_repeated": same_theme}
