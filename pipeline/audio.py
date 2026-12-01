"""Narration (edge-tts), generative score, SFX, mix, SRT and final assembly."""
from __future__ import annotations

import hashlib
import shutil
import subprocess
import wave
from pathlib import Path

try:
    import numpy as np
except ImportError:  # only needed when audio is actually generated
    np = None

SR = 44100
_CHORDS = {"minor": [(220, 261.6, 329.6), (174.6, 220, 261.6), (261.6, 329.6, 392), (196, 246.9, 293.7)],
           "major": [(261.6, 329.6, 392), (196, 246.9, 293.7), (220, 277.2, 329.6), (174.6, 220, 261.6)]}


def _np():
    if np is None:
        raise RuntimeError("numpy is required: pip install numpy")
    return np


def _wav(path, arr):
    n = _np()
    pcm = (n.clip(arr, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())


def _run(cmd):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError("ffmpeg failed: " + (r.stderr or "")[-600:])


def probe_duration(clip) -> float:
    probe = shutil.which("ffprobe")
    if not probe:
        ff = shutil.which("ffmpeg")
        cand = Path(ff).with_name("ffprobe.exe" if ff and ff.endswith(".exe") else "ffprobe") if ff else None
        probe = str(cand) if cand and cand.exists() else None
    if not probe:
        return 0.0
    r = subprocess.run([probe, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(clip)],
                       capture_output=True, text=True)
    try:
        return max(0.0, float(r.stdout.strip()))
    except ValueError:
        return 0.0


def narrate(scenes, wd, voice, rate, log=print) -> dict:
    """Return {scene_index: clip_path}. Any TTS problem degrades to silence, never to a crash."""
    try:
        import asyncio
        import edge_tts
    except ImportError:
        log("[audio] edge-tts not installed (pip install edge-tts); continuing without narration")
        return {}
    clips, failed = {}, False
    for i, sc in enumerate(scenes):
        text = str(sc.get("text", "")).strip()
        if not text:
            continue
        clip = Path(wd) / f"narr_{i:03d}_{hashlib.sha1((voice + rate + text).encode()).hexdigest()[:8]}.mp3"
        if not (clip.exists() and clip.stat().st_size > 0):
            try:
                asyncio.run(edge_tts.Communicate(text, voice, rate=rate).save(str(clip)))
            except Exception as exc:
                if not failed:
                    log(f"[audio] narration unavailable ({type(exc).__name__}: {exc}); continuing silent")
                failed = True
                clip.unlink(missing_ok=True)
                continue
        clips[i] = clip
    return clips


def make_music(path, total, shots):
    n = _np()
    count = {}
    for s in shots:
        count[s.get("emotion")] = count.get(s.get("emotion"), 0) + 1
    top = max(count, key=count.get) if count else "determined"
    chords = _CHORDS["major" if top in ("joy", "curiosity") else "minor"]
    N = int(max(total, 1) * SR)
    t = n.arange(N, dtype="float32") / SR
    out = n.zeros(N, "float32")
    seg = 4.0
    for k in range(int(total // seg) + 1):
        a, b = int(k * seg * SR), min(N, int((k + 1) * seg * SR))
        if a >= b:
            break
        tt = t[a:b] - t[a]
        env = n.minimum(1, tt / 1.2) * n.minimum(1, (seg - tt).clip(0) / 1.2)
        out[a:b] = sum(n.sin(2 * n.pi * f * tt) + .3 * n.sin(4 * n.pi * f * tt) for f in chords[k % 4]) * env / 9
    _wav(path, out * .6)


def make_sfx(path, total, shots):
    n = _np()
    N = int(max(total, 1) * SR)
    out = n.zeros(N, "float32")
    rng = n.random.RandomState(7)
    last = None
    for s in shots:
        if s["parent"] == last:
            continue
        last = s["parent"]
        a = int(s["start"] * SR)
        L = min(int(.35 * SR), N - a)
        if L <= 0:
            continue
        x = n.linspace(0, 1, L, dtype="float32")
        out[a:a + L] += (rng.randn(L).astype("float32") * n.sin(n.pi * x) ** 2) * .08
    _wav(path, out)


def mix(out, total, music, sfx, narr, musicvol, ffmpeg):
    ins = ["-i", music, "-i", sfx]
    flt = [f"[0:a]volume={musicvol}[m]", "[1:a]volume=0.6[s]"]
    labels = ["[m]", "[s]"]
    for k, (clip, at) in enumerate(narr):
        ins += ["-i", clip]
        ms = max(0, int(at * 1000))
        flt.append(f"[{k + 2}:a]aformat=sample_rates={SR}:channel_layouts=mono,adelay={ms}|{ms}[n{k}]")
        labels.append(f"[n{k}]")
    flt.append("".join(labels) + f"amix=inputs={len(labels)}:normalize=0:duration=longest,alimiter=limit=0.95[o]")
    _run([ffmpeg, "-y", *ins, "-filter_complex", ";".join(flt), "-map", "[o]", "-t", f"{total:.3f}",
          "-ar", SR, "-ac", "1", out])


def _ts(x):
    ms = int(round(x * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def write_srt(path, shots):
    rows = [f"{i}\n{_ts(s['start'])} --> {_ts(s['start'] + s['duration'])}\n{s['text']}\n"
            for i, s in enumerate(shots, 1)]
    Path(path).write_text("\n".join(rows), encoding="utf-8")


def assemble(video, mixed, srt, out, ffmpeg):
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    has_srt = Path(srt).is_file() and Path(srt).stat().st_size > 0
    cmd = [ffmpeg, "-y", "-i", video, "-i", mixed] + (["-i", srt] if has_srt else [])
    cmd += ["-map", "0:v", "-map", "1:a"] + (["-map", "2:0", "-c:s", "mov_text"] if has_srt else [])
    cmd += ["-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", out]
    _run(cmd)
