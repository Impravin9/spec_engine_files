"""Story intelligence: cast detection, per-scene location/time/emotion/action, story bible."""
from __future__ import annotations

import re
from typing import Any

_HON = re.compile(r"\b(?:Captain|Commander|General|Admiral|Colonel|King|Queen|Emperor|Empress|Pharaoh|Prince|Princess|"
                  r"Lord|Lady|Sir|Dr|Doctor|Mr|Mrs|Ms|Saint|Pope|Chief)\.?\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)")
_PAIR = re.compile(r"\b([A-Z][a-z]+)\s+([A-Z][a-z]+)\b")
_PLACE = re.compile(r"\b(?:in|at|to|from|near|across|through)\s+((?:the\s+)?[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)")
_LOC = (("battlefield", r"battle|war\b|soldiers?|army|siege|troops"),
        ("water", r"\bsea\b|ocean|river|lake|ship|boat|harbou?r|coast|steamer|liner|vessel|waves"),
        ("forest", r"forest|woods?\b|jungle|shrub|grove"),
        ("interior", r"\broom\b|house|\bhome\b|castle|palace|church|temple|workshop|pharmacy|inside|\bhall\b|shop|laborator"),
        ("village", r"village|town|city|street|market"))
_TIME = (("night", r"night|midnight|darkness|moonlit|\bdark\b"), ("dawn", r"dawn|sunrise|morning"),
         ("dusk", r"dusk|sunset|evening|twilight"))
_EMO = (("fear", r"fear|afraid|terror|panic|danger|dread|scared"), ("anger", r"anger|angry|furious|rage|attack|war\b|battle"),
        ("sadness", r"sad|died|death|dead|lost|grief|tragedy|tragic|never see|sick|addict"),
        ("joy", r"smil|laugh|joy|celebrat|happy|triumph|praised|success"),
        ("curiosity", r"discover|found|curious|wonder|mystery|first|invent|noticed|chewed"))
_ACT = (("fall", r"\b(?:fell|falls|collapsed|sank|died)\b"), ("run", r"\b(?:ran|rushed|fled|raced|sprinted)\b"),
        ("walk", r"\b(?:walked|drove|climbed|travel\w*|went|left|marched|journey\w*|sailed)\b"),
        ("discover", r"\b(?:found|discovered|noticed|realised|realized|saw)\b"),
        ("speak", r"\b(?:said|told|asked|declared|shouted|spoke|praised|warned|sent)\b"),
        ("react", r"\b(?:feared|smiled|laughed|gasped|cried|waited|shuddered)\b"))


def _first(rules, text, default):
    for key, rx in rules:
        if re.search(rx, text, re.I):
            return key
    return default


def _dedupe(names: list[str]) -> list[str]:
    out: list[str] = []
    for n in names:
        if n and n not in out and not any(o != n and n in o.split() for o in out):
            out.append(n)
    return out


def _detect(texts: list[str]) -> list[str]:
    from .spec_engine import load_tables
    lex = {k.lower() for k in load_tables().get("_first", {})}
    found: list[tuple[int, str]] = []
    for t in texts:
        for m in _HON.finditer(t):
            found.append((m.start(), m.group(1)))
        for m in _PAIR.finditer(t):
            if m.group(1).lower() in lex:
                found.append((m.start(), f"{m.group(1)} {m.group(2)}"))
    return _dedupe([n for _, n in found])[:8]


def _plan_names(chars) -> list[str]:
    out = []
    for c in chars or []:
        n = c.get("name") if isinstance(c, dict) else c
        if isinstance(n, str) and n.strip():
            out.append(n.strip())
    return list(dict.fromkeys(out))


def analyze(scenes: list[dict[str, Any]], plan_chars=None) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    texts = [str(s.get("text", "")) for s in scenes]
    names = _plan_names(plan_chars) or _detect(texts)
    toks = {n: {w for w in re.findall(r"[A-Za-z']+", n) if len(w) >= 3} for n in names}
    rx: dict[str, re.Pattern[str]] = {}
    for n in names:
        uniq = {w for w in toks[n] if not any(w in toks[m] for m in names if m != n)} if len(toks[n]) > 1 else toks[n]
        rx[n] = re.compile(r"\b(?:%s)\b" % "|".join(map(re.escape, sorted({n, *uniq}, key=len, reverse=True))))
    out, appear, prev, places = [], {n: [] for n in names}, [], []
    for i, (s, t) in enumerate(zip(scenes, texts)):
        here = [n for n in names if rx[n].search(t)]
        for n in here:
            appear[n].append(i)
        # Carry a character across a sentence boundary only when this beat actually
        # uses a personal pronoun. Never populate an object/location/concept shot
        # with the previous scene's cast by default.
        pronoun = re.search(r"\\b(?:he|she|him|her|his|hers|they|them|their|theirs)\\b", t, re.I)
        cast = here or (list(prev) if prev and pronoun else [])
        if here:
            prev = here
        d = dict(s)
        d["characters"] = list(d.get("characters") or cast)
        d.setdefault("location", _first(_LOC, t, "landscape"))
        d.setdefault("time_of_day", _first(_TIME, t, "day"))
        d.setdefault("emotion", _first(_EMO, t, "determined"))
        d.setdefault("action", _first(_ACT, t, "observe"))
        for m in _PLACE.finditer(t):
            p = re.sub(r"^the\s+", "", m.group(1))
            if p not in names and not any(p in n.split() for n in names) and p not in places:
                places.append(p)
        pl = [p for p in places if p in t]
        d.setdefault("tag", pl[0] if pl else "")
        out.append(d)
    chars = {n: {"scenes": appear[n], "first_scene": appear[n][0] if appear[n] else 0} for n in names}
    return out, {"characters": chars, "locations": places[:12]}
