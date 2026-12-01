#!/usr/bin/env python3
"""Compatibility shim: the original LEGO / archive-photo renderers are not bundled.

Renders through the cinematic engine so `cinema.py --style modern` still produces a video.
"""
import argparse
import sys


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("script"); ap.add_argument("out", nargs="?", default="output.mp4"); ap.add_argument("--plan")
    ap.add_argument("--silent", action="store_true"); ap.add_argument("--nomusic", action="store_true")
    ap.add_argument("--preview", action="store_true"); ap.add_argument("--prompt-only", action="store_true")
    ap.add_argument("--prepare-assets-only", action="store_true")
    a, _ = ap.parse_known_args(argv)
    if a.prompt_only or a.prepare_assets_only:
        print("[lego_modern] nothing to prepare: this renderer is not bundled; use --style cinematic.")
        return 0
    print("[lego_modern] original renderer not bundled; using the cinematic engine.", flush=True)
    from cinematic_pipeline import main as cine
    cmd = [a.script, a.out] + (["--plan", a.plan] if a.plan else []) + (["--resolution", "preview"] if a.preview else [])
    cmd += (["--silent"] if a.silent else []) + (["--nomusic"] if a.nomusic else [])
    return cine(cmd)


if __name__ == "__main__":
    sys.exit(main())
