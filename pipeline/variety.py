"""Anti-repetition: per-run theme + shot archetypes, with a small run history."""
from __future__ import annotations

import datetime
import json
import random
from pathlib import Path

ARCHETYPES = ("establish", "approach", "close", "drift", "reveal", "pullback")
PALETTES = ("amber-teal", "ink-crimson", "moss-sand", "slate-gold", "plum-peach", "ocean-ivory")
FONTS = ("serif", "grotesk", "mono-serif", "humanist")
TEXTURES = ("grain", "paper", "dust", "none")
TRANSITIONS = ("dissolve", "dip", "wipe", "push")


def load_history(path) -> list:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (OSError, ValueError):
        return []


def new_theme(hist_path, seed=None) -> dict:
    hist = load_history(hist_path)
    seed = random.randrange(2 ** 31) if seed is None else int(seed)
    rng = random.Random(seed)
    last = (hist[-1].get("theme") or {}) if hist else {}
    pals = [p for p in PALETTES if p != last.get("palette")] or list(PALETTES)
    return {"seed": seed, "palette": rng.choice(pals), "fonts": rng.choice(FONTS),
            "texture": rng.choice(TEXTURES), "transition": rng.choice(TRANSITIONS)}


def assign_archetypes(texts, rng, prev=None) -> list:
    out, last = [], (prev[-1] if prev else None)
    for _ in texts:
        pool = [a for a in ARCHETYPES if a != last]
        last = rng.choice(pool)
        out.append(last)
    return out


def record_run(hist_path, theme, shots) -> None:
    hist = load_history(hist_path)
    hist.append({"time": datetime.datetime.now(datetime.timezone.utc).isoformat(), "theme": theme,
                 "archetypes": [s.get("archetype") for s in shots]})
    p = Path(hist_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(hist[-50:], indent=2), encoding="utf-8")
