#!/usr/bin/env python3
"""Animation entry point. split_script() is shared with the cinematic pipeline.

The Blender procedural backend is not part of this repository; ``--style animation``
therefore renders with the cinematic engine so the default command always works.
"""
from __future__ import annotations

import argparse
import re
import sys

from pipeline.script_parser import clean, merge_date_context

_SENT = re.compile(r"(?<=[.!?])\s+")


def split_script(raw: str) -> list[dict]:
    """Split a script into scene dicts ({'text': ...}): paragraphs, or ~3-sentence groups."""
    _, body = clean(raw)
    paras = [re.sub(r"\s+", " ", p).strip() for p in re.split(r"\n\s*\n", body) if p.strip()]
    paras = merge_date_context(paras)
    if len(paras) <= 1:
        sents = [s for s in _SENT.split(" ".join(paras)) if s.strip()]
        paras = [" ".join(sents[i:i + 3]) for i in range(0, len(sents), 3)]
    return [{"text": p} for p in paras if p]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("script"); ap.add_argument("output"); ap.add_argument("--plan")
    ap.add_argument("--blender"); ap.add_argument("--fps", type=int, default=15)
    ap.add_argument("--seconds", type=float, default=6.0); ap.add_argument("--max-scenes", type=int)
    ap.add_argument("--preview", action="store_true"); ap.add_argument("--silent", action="store_true")
    a = ap.parse_args(argv)
    print("[animation] Using the cinematic engine (info only, not an error).", flush=True)
    from cinematic_pipeline import main as cine
    cmd = [a.script, a.output, "--resolution", "preview" if a.preview else "720p"]
    if a.plan: cmd += ["--plan", a.plan]
    if a.max_scenes is not None: cmd += ["--max-scenes", str(a.max_scenes)]
    if a.silent: cmd.append("--silent")
    return cine(cmd)


if __name__ == "__main__":
    sys.exit(main())
