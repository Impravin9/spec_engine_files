"""Segmentation (one idea per ~2 s), shot planning, keyword labels and frame-exact timing."""
from __future__ import annotations

import re
from pathlib import Path

from .art_direction import classify_visual, visual_direction

FPS_DEFAULT = 30
_CLAUSE = re.compile(r"(?<=[,;:\u2014\u2013])\s+|(?<=[.!?])\s+")
_META = ("characters", "location", "time_of_day", "emotion", "action", "tag")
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
                "layout": "story", "characters": [], "subject": "", "cast_role": "",
                "location": "landscape", "time_of_day": "day", "emotion": "curiosity", "action": "observe", "tag": "",
                "label": "", "shot_type": "medium", "camera": {"zoom": [1.0, 1.04], "pan": [0, 0]}, "plate": None,
                "duration": 2.5}
        base.update(k)
        shots.append(base)

    for i, seg in enumerate(segs):
        a = arch[i % len(arch)] if arch else "wide"
        shot_type, zoom, pan = _CAM.get(a, _CAM["medium"])
        cast = [c for c in (seg.get("characters") or []) if c]
        subject = cast[0] if cast else ""
        visual_type = classify_visual(seg["text"], cast, seg.get("location"))
        # A name in the narration is not a visual instruction. Draw a person only
        # when this beat is genuinely about that person's visible action/reaction.
        if visual_type != "portrait":
            cast = []
            subject = ""
        plate = Path(media_dir) / f"scene_{seg['parent'] + 1:03d}.jpg" if media_dir else None
        add(parent=seg["parent"], seg=i, text=seg["text"], archetype=a, characters=cast, subject=subject,
            visual_type=visual_type, visual_direction=visual_direction(seg["text"], visual_type, a, bool(cast)),
            cast_role=(roles or {}).get(subject, ""), location=seg.get("location") or "landscape",
            time_of_day=seg.get("time_of_day") or "day", emotion=seg.get("emotion") or "determined",
            action=seg.get("action") or "observe", tag=seg.get("tag") or "", label=_label(seg["text"], known, seen),
            shot_type=shot_type, camera={"zoom": zoom, "pan": pan},
            plate=str(plate) if plate and plate.is_file() else None, duration=_estimate(seg["text"]))
    fs = 0
    for s in shots:
        s["frames"] = max(1, round(s["duration"] * FPS_DEFAULT)); s["frame_start"] = fs; s["start"] = fs / FPS_DEFAULT
        fs += s["frames"]
    return shots


def retime(shots, durs, fps):
    """Retiming also enforces a hard four-second maximum per visual beat."""
    out, fs = [], 0
    for s in shots:
        d = float(durs.get(s["seg"], s["duration"])) if s.get("seg") is not None else float(s["duration"])
        parts = max(1, int((max(.5, d) + 3.999) // 4.0))
        remaining = max(.5, d)
        for part in range(parts):
            seconds = min(4.0, remaining)
            n = max(1, round(seconds * fps))
            item = {**s, "id": len(out), "visual_variant": part,
                    "duration": n / fps, "start": fs / fps, "frame_start": fs, "frames": n}
            out.append(item)
            fs += n
            remaining -= n / fps
    return out
