"""Optional word-level sync via faster-whisper; falls back to proportional timing."""
from __future__ import annotations

import threading

LAST_ERROR = ""
_MODEL: dict = {}
_LOCK = threading.Lock()


def transcribe(clip, wd, model="base"):
    global LAST_ERROR
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        LAST_ERROR = "faster-whisper not installed (pip install faster-whisper)"
        return None
    try:
        with _LOCK:
            # Older PyAV versions reject the optional metadata_errors keyword.
            import av
            original_open = av.open
            def compatible_open(*args, **kwargs):
                try:
                    return original_open(*args, **kwargs)
                except TypeError as exc:
                    if "metadata_errors" in kwargs and "metadata_errors" in str(exc):
                        retry = dict(kwargs)
                        retry.pop("metadata_errors", None)
                        return original_open(*args, **retry)
                    raise
            av.open = compatible_open
            try:
                if model not in _MODEL:
                    _MODEL[model] = WhisperModel(model, device="cpu", compute_type="int8")
                m = _MODEL[model]
                segs, _ = m.transcribe(str(clip), word_timestamps=True)
                words = [{"word": w.word, "start": w.start, "end": w.end} for s in segs for w in (s.words or [])]
                return words or None
            finally:
                av.open = original_open
    except Exception as exc:  # model download / decode problems must never stop a render
        LAST_ERROR = f"{type(exc).__name__}: {exc}"
        return None


def align(texts, words, total):
    """Split ``total`` seconds across ``texts`` using spoken word times when available."""
    n = len(texts)
    counts = [max(1, len(t.split())) for t in texts]
    if n == 1:
        return [float(total)]
    if not words:
        s = sum(counts)
        return [total * c / s for c in counts]
    ends, cum, s = [], 0, sum(counts)
    for c in counts[:-1]:
        cum += c
        ends.append(float(words[max(0, min(len(words) - 1, round(cum / s * len(words)) - 1))]["end"]))
    ends.append(float(total))
    durs = [max(.8, b - a) for a, b in zip([0.0] + ends[:-1], ends)]
    k = total / sum(durs)
    return [d * k for d in durs]
