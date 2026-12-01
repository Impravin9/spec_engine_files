"""Segmentation (one idea per ~2 s), shot planning, keyword labels and frame-exact timing."""
from __future__ import annotations

import re
from pathlib import Path

FPS_DEFAULT = 30
_CLAUSE = re.compile(r"(?<=[,;:\u2014\u2013])\s+|(?<=[.!?])\s+")
_META = ("characters", "location", "time_of_day", "emotion", "action", "tag", "visual_subject", "visual_objects", "visual_action", "visual_location", "visual_archetype", "visual_mode", "visual_description")
_CAP = re.compile(r"\b[A-Z][a-z]+(?:\s[A-Z][a-z]+)*\b|\b(?:1[0-9]{3}|20[0-9]{2})\b")
_CAM = {"wide": ("wide", [1.0, 1.04], [0.01, 0]), "medium": ("medium", [1.0, 1.05], [-0.01, 0]),
        "object": ("medium", [1.0, 1.04], [0, 0]), "concept": ("medium", [1.0, 1.03], [0, 0]),
        "close": ("close", [1.0, 1.05], [0, 0])}
_STOP = {"The", "A", "An", "It", "He", "She", "They", "This", "That", "But", "And", "In", "On", "At", "His", "Her", "Its", "Then", "Later"}


def _estimate(text: str) -> float:
    return min(2.8, max(1.5, len(text.split()) / 2.6 + .3))


def _chunks(text: str) -> list[str]:
    out: list[str] = []
    for part in (p for p in _CLAUSE.split(text.strip()) if p):
        w = part.split()
        if len(w) > 7:
            k = -(-len(w) // 6)
            size = -(-len(w) // k)
            out += [" ".join(w[i:i + size]) for i in range(0, len(w), size)]
        else:
            out.append(part)
    merged: list[str] = []
    for c in out:
        if merged and len(c.split()) < 3:
            merged[-1] += " " + c
        else:
            merged.append(c)
    if len(merged) > 1 and len(merged[0].split()) < 3:
        merged = [merged[0] + " " + merged[1]] + merged[2:]
    return merged


def segment(scenes):
    """Split scenes into short clause-sized segments; each keeps its parent scene index and metadata."""
    segs = []
    for p, sc in enumerate(scenes):
        for c in _chunks(str(sc.get("text", ""))):
            segs.append({"text": c, "parent": p, **{m: sc.get(m) for m in _META}})
    return segs


def _label(text, known, seen):
    for m in _CAP.finditer(text):
        w = m.group(0)
        if w in seen or w in _STOP:
            continue
        if m.start() == 0 and " " not in w and w not in known and not w.isdigit():
            continue
        seen.add(w)
        return w
    return ""


def build_shots(segs, bible, title, roles, media_dir, arch, theme_seed):
    chars = list((bible or {}).get("characters", {}))
    known = set(chars) | set((bible or {}).get("locations", []))
    for n in chars:
        known |= set(n.split())
    seen: set[str] = set()
    shots: list[dict] = []

    def add(**k):
        base = {"id": len(shots), "parent": -1, "seg": None, "text": "", "archetype": "concept", "kind": "story",
                "layout": "story", "characters": [], "subject": chars[0] if chars else "Protagonist", "cast_role": "",
                "location": "landscape", "time_of_day": "day", "emotion": "curiosity", "action": "observe", "tag": "",
                "label": "", "shot_type": "medium", "camera": {"zoom": [1.0, 1.04], "pan": [0, 0]}, "plate": None,\n                "visual_subject": "", "visual_objects": [], "visual_action": "", "visual_location": "",\n                "visual_mode": "story", "visual_description": "",
                "duration": 2.5}
        base.update(k)
        shots.append(base)

    add(kind="hook", characters=chars[:1], duration=2.5)           # "?" question slide with the protagonist
    for i, seg in enumerate(segs):
        a = seg.get("visual_archetype") or (arch[i % len(arch)] if arch else "wide")
        shot_type, zoom, pan = _CAM.get(a, _CAM["medium"])
        cast = [c for c in (seg.get("characters") or []) if c]
        subject = cast[0] if cast else (chars[0] if chars else "Protagonist")
        plate = Path(media_dir) / f"scene_{seg['parent'] + 1:03d}.jpg" if media_dir else None
        add(parent=seg["parent"], seg=i, text=seg["text"], archetype=a, characters=cast, subject=subject,
            cast_role=(roles or {}).get(subject, ""), location=seg.get("location") or "landscape",
            time_of_day=seg.get("time_of_day") or "day", emotion=seg.get("emotion") or "determined",
            action=seg.get("action") or "observe", tag=seg.get("tag") or "", label=_label(seg["text"], known, seen),\n            visual_subject=seg.get("visual_subject", ""), visual_objects=seg.get("visual_objects", []),\n            visual_action=seg.get("visual_action", ""), visual_location=seg.get("visual_location", ""),\n            visual_mode=seg.get("visual_mode", "story"), visual_description=seg.get("visual_description", ""),
            shot_type=shot_type, camera={"zoom": zoom, "pan": pan},
            plate=str(plate) if plate and plate.is_file() else None, duration=_estimate(seg["text"]))
    add(kind="timeline", parent=-2, duration=4.0)                   # "so what" era timeline
    add(kind="outro", parent=-3, duration=6.0)                      # click-video + subscribe/bell outro
    fs = 0
    for s in shots:
        s["frames"] = max(1, round(s["duration"] * FPS_DEFAULT)); s["frame_start"] = fs; s["start"] = fs / FPS_DEFAULT
        fs += s["frames"]
    return shots


def retime(shots, durs, fps):
    out, fs = [], 0
    for s in shots:
        d = float(durs.get(s["seg"], s["duration"])) if s.get("seg") is not None else float(s["duration"])
        n = max(1, round(max(.5, d) * fps))
        out.append({**s, "duration": n / fps, "start": fs / fps, "frame_start": fs, "frames": n})
        fs += n
    return out
