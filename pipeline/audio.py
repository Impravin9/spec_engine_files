"""Narration (edge-tts), generative score, SFX, mix, SRT and final assembly."""
from __future__ import annotations

import hashlib
import os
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


def _sapi(text, clip):
    """Offline Windows voice (System.Speech) -> wav. Returns True on success."""
    if os.name != "nt":
        return False
    tmp = Path(str(clip) + ".txt")
    tmp.write_text(text, encoding="utf-8")
    ps = ("Add-Type -AssemblyName System.Speech; $s=New-Object System.Speech.Synthesis.SpeechSynthesizer;"
          "$s.SetOutputToWaveFile($env:TTS_OUT); $s.Speak([IO.File]::ReadAllText($env:TTS_IN,[Text.Encoding]::UTF8)); $s.Dispose()")
    try:
        subprocess.run(["powershell", "-NoProfile", "-Command", ps], timeout=120, capture_output=True,
                       env={**os.environ, "TTS_OUT": str(clip), "TTS_IN": str(tmp)})
    except (OSError, subprocess.SubprocessError):
        return False
    finally:
        tmp.unlink(missing_ok=True)
    return clip.exists() and clip.stat().st_size > 0


def narrate(scenes, wd, voice, rate, log=print) -> dict:
    """Return {scene_index: clip_path}. edge-tts (with timeout) -> offline Windows voice -> silence; never hangs/crashes."""
    import asyncio
    timeout = float(os.environ.get("CINEMA_TTS_TIMEOUT", "40"))
    try:
        import edge_tts
    except ImportError:
        edge_tts = None
        log("[audio] edge-tts not installed (pip install -U edge-tts); trying offline voice")

    async def _save(text, clip):
        await asyncio.wait_for(edge_tts.Communicate(text, voice, rate=rate).save(str(clip)), timeout)

    clips, use_edge, warned = {}, edge_tts is not None, False
    for i, sc in enumerate(scenes):
        text = str(sc.get("text", "")).strip()
        if not text:
            continue
        key = hashlib.sha1((voice + rate + text).encode()).hexdigest()[:8]
        mp3, wav = Path(wd) / f"narr_{i:03d}_{key}.mp3", Path(wd) / f"narr_{i:03d}_{key}.wav"
        hit = next((c for c in (mp3, wav) if c.exists() and c.stat().st_size > 0), None)
        if not hit and use_edge:
            try:
                asyncio.run(_save(text, mp3))
                hit = mp3
            except (Exception, asyncio.CancelledError) as exc:
                mp3.unlink(missing_ok=True)
                use_edge = False
                log(f"[audio] edge-tts unavailable ({type(exc).__name__}); switching to offline voice")
        if not hit and _sapi(text, wav):
            hit = wav
        if hit:
            clips[i] = hit
            log(f"[audio] narration {len(clips)}/{len(scenes)}")
        elif not warned:
            warned = True
            log("[audio] no narration voice available; continuing silent (music only)")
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
        if s["parent"] == last or s["parent"] < 0 and s.get("kind") != "hook":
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
    flt = [f"[0:a]volume={musicvol}[m]", "[1:a]volume=0.35[s]"]
    labels = ["[m]", "[s]"]
    for k, (clip, at) in enumerate(narr):
        ins += ["-i", clip]
        ms = max(0, int(at * 1000))
        flt.append(f"[{k + 2}:a]aformat=sample_rates={SR}:channel_layouts=mono,adelay={ms}|{ms}[n{k}]")
        labels.append(f"[n{k}]")
    flt.append("".join(labels) + f"amix=inputs={len(labels)}:normalize=0:duration=longest,loudnorm=I=-23:TP=-2:LRA=7,alimiter=limit=0.95[o]")
    _run([ffmpeg, "-y", *ins, "-filter_complex", ";".join(flt), "-map", "[o]", "-t", f"{total:.3f}",
          "-ar", SR, "-ac", "2", out])


def _ts(x):
    ms = int(round(x * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def write_srt(path, shots):
    rows = [f"{i}\n{_ts(s['start'])} --> {_ts(s['start'] + s['duration'])}\n{s['text']}\n"
            for i, s in enumerate([x for x in shots if x.get("text")], 1)]
    Path(path).write_text("\n".join(rows), encoding="utf-8")


def assemble(video, mixed, srt, out, ffmpeg):
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    has_srt = bool(srt) and Path(srt).is_file() and Path(srt).stat().st_size > 0
    cmd = [ffmpeg, "-y", "-i", video, "-i", mixed] + (["-i", srt] if has_srt else [])
    cmd += ["-map", "0:v", "-map", "1:a"] + (["-map", "2:0", "-c:s", "mov_text"] if has_srt else [])
    cmd += ["-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", out]
    _run(cmd)
