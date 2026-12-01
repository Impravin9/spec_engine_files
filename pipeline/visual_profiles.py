"""Presentation-only normalization for the browser cinematic stage.

The Spec Engine remains the owner of story/spec decisions. This adapter only
fills safe visual defaults and preserves every field already authored upstream.
"""
from __future__ import annotations

from typing import Any


def apply_cinematic_story_visuals(shots: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for source in shots:
        shot = dict(source)
        text = " ".join(str(shot.get(k, "")) for k in ("text", "action", "description")).lower()
        if not shot.get("action"):
            if any(w in text for w in ("running", "ran ", "sprint", "flee")):
                shot["action"] = "run"
            elif any(w in text for w in ("walk", "travel", "approach", "journey")):
                shot["action"] = "walk"
            elif any(w in text for w in ("fight", "battle", "attack", "strike")):
                shot["action"] = "fight"
            elif any(w in text for w in ("speak", "said", "talk", "conversation")):
                shot["action"] = "talk"
            else:
                shot["action"] = "observe"
        if not shot.get("emotion"):
            if any(w in text for w in ("fear", "terrified", "panic", "danger")):
                shot["emotion"] = "fear"
            elif any(w in text for w in ("joy", "celebrate", "happy", "triumph")):
                shot["emotion"] = "joy"
            elif any(w in text for w in ("grief", "sad", "mourn", "loss")):
                shot["emotion"] = "sadness"
            elif any(w in text for w in ("anger", "furious", "rage")):
                shot["emotion"] = "anger"
            elif any(w in text for w in ("wonder", "discover", "mystery", "curious")):
                shot["emotion"] = "curiosity"
            else:
                shot["emotion"] = "determined"
        shot.setdefault("location", shot.get("environment", "landscape"))
        shot.setdefault("time_of_day", "day")
        out.append(shot)
    return out
