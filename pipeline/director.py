"""Segmentation, shot planning and frame-exact timing."""
from __future__ import annotations

import re
from pathlib import Path

_SENT = re.compile(r"(?<=[.!?])\s+")
_META = ("characters", "location", "time_of_day", "emotion", "action", "tag")
_CAM = {"establish": ("wide", [1.0, 1.08], [0, 0]), "approach": ("medium", [1.0, 1.18], [0, 0]),
        "close": ("close", [1.05, 1.22], [0.01, 0]), "drift": ("medium", [1.08, 1.08], [0.02, 0]),
        "reveal": ("wide", [1.25, 1.0], [0, 0]), "pullback": ("medium", [1.2, 1.0], [0, 0])}


def _estimate(text: str) -> float:
    return max(2.5, len(text.split()) / 2.5 + .4)


def segment(scenes):
    """Split scenes into ~8-30 word segments; each keeps its parent scene index and metadata."""
    segs = []
    for p, sc in enumerate(scenes):
        buf, words = [], 0
        sents = [s for s in _SENT.split(str(sc.get("text", "")).strip()) if s]
        for k, s in enumerate(sents):
            buf.append(s); words += len(s.split())
            if words >= 14 or k == len(sents) - 1:
                segs.append({"text": " ".join(buf), "parent": p, **{m: sc.get(m) for m in _META}})
                buf, words = [], 0
    return segs


def build_shots(segs, bible, title, roles, media_dir, arch, theme_seed):
    shots, fs = [], 0
    for i, seg in enumerate(segs):
        a = arch[i % len(arch)] if arch else "establish"
        shot_type, zoom, pan = _CAM.get(a, _CAM["approach"])
        cast = [c for c in (seg.get("characters") or []) if c]
        subject = cast[0] if cast else "Protagonist"
        dur = _estimate(seg["text"])
        plate = Path(media_dir) / f"scene_{seg['parent'] + 1:03d}.jpg" if media_dir else None
        shots.append({
            "id": i, "parent": seg["parent"], "text": seg["text"], "archetype": a, "layout": "story",
            "characters": cast, "subject": subject, "cast_role": (roles or {}).get(subject, ""),
            "location": seg.get("location") or "landscape", "time_of_day": seg.get("time_of_day") or "day",
            "emotion": seg.get("emotion") or "determined", "action": seg.get("action") or "observe",
            "tag": (title[:40] if i == 0 and title else seg.get("tag") or ""), "shot_type": shot_type,
            "camera": {"zoom": zoom, "pan": pan}, "plate": str(plate) if plate and plate.is_file() else None,
            "duration": dur, "start": fs / 24, "frame_start": fs, "frames": max(1, round(dur * 24))})
        fs += shots[-1]["frames"]
    return shots


def retime(shots, durs, fps):
    out, fs = [], 0
    for i, s in enumerate(shots):
        d = max(.5, float(durs.get(i, s["duration"])))
        n = max(1, round(d * fps))
        out.append({**s, "duration": n / fps, "start": fs / fps, "frame_start": fs, "frames": n})
        fs += n
    return out
