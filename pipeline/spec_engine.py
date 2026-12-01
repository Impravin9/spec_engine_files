"""Rule-based master-spec generator (no AI model, no network, stdlib only).

Reads the story bible produced by ``pipeline.story`` and the script text, detects era / region / role /
gender with regex + lookup tables (``config/spec_tables.json``), and builds a fresh cast style for every
production.  A persistent registry guarantees that no two scripts share the same character look.

The result is additive: ``attach()`` only adds a ``cast_style`` key to shots; the browser renderer
(``web_renderer/stage.js``) uses it when present and otherwise draws characters exactly as before.

Standalone preview (no rendering):  python -m pipeline.spec_engine myscript.txt --out spec_out
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import random
import re
import sys
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any

TABLES_PATH = Path(__file__).resolve().parents[1] / "config" / "spec_tables.json"
REGISTRY_LIMIT = 200
STYLE = ("2D flat cartoon, whiteboard-doodle meets storybook illustration. Characters: perfectly round white "
         "head, thick black outline, two dot eyes, no nose, thin expressive brows, small simple mouth, thin black "
         "stick limbs with mitten hands. Background: detailed painterly cartoon, thick outlines, cel shading, "
         "soft gradients, saturated colors, motivated lighting.")
HAT_COLORS = ("charcoal", "brown", "navy", "olive", "maroon", "slate blue")
SCARF_COLORS = ("cream", "white", "grey")
_KEYS = ("k1", "k2", "k3")

_SENT = re.compile(r"(?<=[.!?])\s+")
_F = re.compile(r"\b(?:she|her|hers|herself)\b", re.I)
_M = re.compile(r"\b(?:he|him|his|himself)\b", re.I)
_BC = re.compile(r"(\d[\d,]*)\s*(?:BC|BCE)\b")
_AD = re.compile(r"\b(\d{3,4})\s*(?:AD|CE)\b")
_YEAR = re.compile(r"\b(1\d{3}|20\d{2})\b")
_CENT = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)[- ]century(\s+(?:BC|BCE))?", re.I)
_AGO = re.compile(r"\b(\d[\d,]*)\s*(thousand|million)?\s+years\s+ago", re.I)


class SpecError(ValueError):
    """Raised for unusable tables, registries or inputs."""


# ----------------------------------------------------------------------------- tables
_CACHE: dict[str, dict[str, Any]] = {}


def _rx(pattern: str) -> re.Pattern[str]:
    return re.compile(r"\b(?:%s)\b" % pattern, re.I)


def load_tables(path: str | Path | None = None) -> dict[str, Any]:
    """Load and compile the lookup tables once per path."""
    p = Path(path or TABLES_PATH)
    key = str(p.resolve())
    if key in _CACHE:
        return _CACHE[key]
    try:
        raw = json.loads(p.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        raise SpecError(f"spec tables not found: {p}") from None
    except json.JSONDecodeError as exc:
        raise SpecError(f"invalid JSON in {p}: line {exc.lineno}, column {exc.colno}: {exc.msg}") from None
    for k in ("colors", "skins", "hairs", "hair_styles", "hair_style_text", "hat_text", "dark", "warm",
              "eras", "regions", "roles", "aliases"):
        if k not in raw:
            raise SpecError(f"{p}: missing key '{k}'")
    if not raw["eras"]:
        raise SpecError(f"{p}: 'eras' must not be empty")
    colors = raw["colors"]
    for c in (*HAT_COLORS, *SCARF_COLORS):
        if c not in colors:
            raise SpecError(f"{p}: colors must define '{c}'")
    for e in raw["eras"]:
        for c in e["coats"]:
            if c not in colors:
                raise SpecError(f"{p}: era '{e['name']}' uses unknown color '{c}'")
    for r in raw["regions"]:
        for c in r["accents"]:
            if c not in colors:
                raise SpecError(f"{p}: region '{r['name']}' uses unknown color '{c}'")
    for name, role in raw["roles"].items():
        if role.get("coat") and role["coat"] not in colors:
            raise SpecError(f"{p}: role '{name}' uses unknown color '{role['coat']}'")
    for alias, target in raw["aliases"].items():
        if target not in raw["roles"]:
            raise SpecError(f"{p}: alias '{alias}' points to unknown role '{target}'")
    t = dict(raw)
    t["eras"] = [dict(e, _kw=_rx(e["keywords"])) for e in raw["eras"]]
    t["regions"] = [dict(r, _kw=_rx(r["keywords"])) for r in raw["regions"]]
    role_map = {r: r for r in raw["roles"]}
    role_map.update(raw["aliases"])
    keys = "|".join(sorted(map(re.escape, role_map), key=len, reverse=True))
    t["_role_map"], t["_role_keys"] = role_map, keys
    t["_role_rx"] = re.compile(r"\b(%s)(?:s|es)?\b" % keys, re.I)
    t["_dark"], t["_warm"] = re.compile(raw["dark"], re.I), re.compile(raw["warm"], re.I)
    t["_first"] = {n: g for g in ("m", "f") for n in raw.get("first_names", {}).get(g, [])}
    _CACHE[key] = t
    return t


# ----------------------------------------------------------------------------- detection
def _year(s: str) -> int | None:
    m = _BC.search(s)
    if m:
        return -int(m.group(1).replace(",", ""))
    m = _CENT.search(s)
    if m:
        n = int(m.group(1))
        return -(n * 100 - 50) if m.group(2) else (n - 1) * 100 + 50
    m = _AD.search(s)
    if m:
        return int(m.group(1))
    m = _AGO.search(s)
    if m:
        mult = {"thousand": 1000, "million": 10 ** 6}.get((m.group(2) or "").lower(), 1)
        return datetime.date.today().year - int(m.group(1).replace(",", "")) * mult
    m = _YEAR.search(s)
    return int(m.group(1)) if m else None


def _era_for_year(t: dict[str, Any], year: int) -> dict[str, Any]:
    eras = t["eras"]
    if year < eras[0]["from"]:
        return eras[0]
    for e in eras:
        if e["from"] <= year < e["to"]:
            return e
    return eras[-1]


def _contexts(t: dict[str, Any], texts: list[str]) -> tuple[list[dict[str, Any]], list[list[str]]]:
    """Era per scene and region hits per scene.

    Explicit years are strong evidence and always win; era keywords are used only when the script has no year
    at all.  Region mentions (a ship's nationality, a passing country) are weak, so they are kept as per-scene
    hits and resolved by frequency instead of being carried forward.
    """
    years = [_year(x) for x in texts]
    anchored = any(y is not None for y in years)
    era = None
    eras: list[Any] = []
    for x, y in zip(texts, years):
        if y is not None:
            e = _era_for_year(t, y)
        elif anchored:
            e = None
        else:
            e = next((k for k in t["eras"] if k["_kw"].search(x)), None)
        era = e or era
        eras.append(era)
    first = next((e for e in eras if e), t["eras"][-1])
    hits = [[r["name"] for r in t["regions"] if r["_kw"].search(x)] for x in texts]
    return [e or first for e in eras], hits


def _alias_map(names: list[str], extra: dict[str, list[str]] | None = None) -> dict[str, re.Pattern[str]]:
    """Per-character name patterns; a token shared by several characters (a surname) is not an alias."""
    toks = {n: {x for x in re.findall(r"[A-Za-z']+", n) if len(x) >= 4} for n in names}
    count = Counter(x.lower() for v in toks.values() for x in v)
    out = {}
    for n in names:
        alts = {n, *[x for x in toks[n] if count[x.lower()] == 1], *(extra or {}).get(n, [])}
        out[n] = re.compile(r"\b(?:%s)\b" % "|".join(sorted(map(re.escape, alts), key=len, reverse=True)), re.I)
    return out


def _genders(texts: list[str], aliases: dict[str, re.Pattern[str]]) -> dict[str, str | None]:
    """Pronoun evidence per character: after a name, and in following name-less sentences."""
    cnt = {n: [0, 0] for n in aliases}
    if len(aliases) == 1:  # a single-character script: every pronoun belongs to that character
        n = next(iter(aliases))
        blob = " ".join(texts)
        cnt[n] = [len(_F.findall(blob)), len(_M.findall(blob))]
    else:
        last, carry = None, 0  # a pronoun only counts in the name's own sentence or the one right after it
        for text in texts:
            for sent in _SENT.split(text):
                hits = [(m.start(), n) for n, rx in aliases.items() for m in [rx.search(sent)] if m]
                if len(hits) == 1:
                    last, carry = hits[0][1], 1
                    tail = sent[hits[0][0]:]
                elif hits:
                    last, carry, tail = None, 0, ""
                elif carry > 0:
                    carry -= 1
                    tail = sent
                else:
                    last, tail = None, ""
                if last and tail:
                    cnt[last][0] += len(_F.findall(tail))
                    cnt[last][1] += len(_M.findall(tail))
    return {n: ("f" if f > m else "m" if m > f else None) for n, (f, m) in cnt.items()}


_TITLES = {"m": "Mr|Mister|Sir|King|Lord|Prince|Emperor|Father|Brother", "f": "Mrs|Miss|Ms|Queen|Lady|Princess|Empress|Madam|Mother|Sister"}


def _name_gender(t: dict[str, Any], name: str, alias: re.Pattern[str], text: str) -> str | None:
    """Honorific before the name, else the first name from the lexicon; None when neither says."""
    for g, titles in _TITLES.items():
        if re.search(r"\b(?:%s)\.?\s+(?:[A-Z][a-z]+\s+){0,2}%s" % (titles, alias.pattern), text, re.I):
            return g
    toks = re.findall(r"[A-Za-z']+", name)
    if toks and t["_first"].get(toks[0].lower()):
        return t["_first"][toks[0].lower()]
    for m in re.finditer(r"\b([A-Z][a-z]+)\s+(?:%s)" % alias.pattern, text):  # "Cyril Evans" when the cast only has "Evans"
        if t["_first"].get(m.group(1).lower()):
            return t["_first"][m.group(1).lower()]
    return None


def _role_for(t: dict[str, Any], alias: re.Pattern[str], text: str) -> str | None:
    """Role bound to a name by explicit phrasing ('chemist named X', 'X, the king', 'X was a farmer')."""
    a = alias.pattern
    k = t["_role_keys"]
    pats = (r"\b(?P<role>%s)(?:s|es)?\s+(?:named\s+|called\s+)?(?:%s)" % (k, a),
            r"(?:%s),?\s+(?:the|an?|as)\s+(?:\w+\s+){0,2}?(?P<role>%s)\b" % (a, k),
            r"(?:%s)\s+(?:was|is)\s+(?:the|an?)\s+(?:\w+\s+){0,2}?(?P<role>%s)\b" % (a, k))
    for p in pats:
        m = re.search(p, text, re.I)
        if m:
            return t["_role_map"][m.group("role").lower()]
    return None


# ----------------------------------------------------------------------------- registry
def load_registry(path: str | Path | None) -> dict[str, Any]:
    if not path or not Path(path).exists():
        return {"productions": {}}
    try:
        reg = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SpecError(f"unreadable spec registry {path}: {exc}. Fix or delete the file.") from None
    if not isinstance(reg, dict) or not isinstance(reg.get("productions"), dict):
        raise SpecError(f"spec registry {path} has an unexpected format. Fix or delete the file.")
    return reg


def save_registry(path: str | Path, reg: dict[str, Any]) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=p.parent, prefix=".spec_registry_", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(reg, fh, indent=1)
        os.replace(tmp, p)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


# ----------------------------------------------------------------------------- generation
def _draw(t, rng, g, era, region, role) -> dict[str, Any]:
    colors = t["colors"]
    skin_n, skin = rng.choice(t["skins"])
    hair_n, hair = rng.choice(t["hairs"])
    hair_style = rng.choice(t["hair_styles"][g])
    role = role or {}
    coat_n = role.get("coat") or rng.choice(era["coats"])
    accent_n = rng.choice(region["accents"] if region else era["coats"])
    hat = role.get("hat")
    if hat is None:
        if region and region.get("hat") is not None and rng.random() < .85:
            hat = region["hat"]
        else:
            hat = rng.choice(era["hats"][g])
    hat_n = accent_n if hat == 4 else rng.choice(SCARF_COLORS if hat == 5 else HAT_COLORS)
    robe = bool(role["robe"]) if "robe" in role else rng.random() < era["robe"][g]
    beard = 1 if g == "m" and rng.random() < .3 else 0
    outfit = role.get("outfit") or rng.choice(era["outfits"][g])
    d = {"skin_n": skin_n, "skin": skin, "hair_n": hair_n, "hair": hair, "hair_style": hair_style,
         "coat_n": coat_n, "coat": colors[coat_n], "accent_n": accent_n, "accent": colors[accent_n],
         "hat": hat, "hat_n": hat_n, "hat_color": colors[hat_n], "robe": int(robe), "beard": beard,
         "outfit": outfit, "height": round(.9 + rng.random() * .16, 2), "build": round(.9 + rng.random() * .2, 2),
         "accessory": 1 if era["name"] == "prehistoric" and rng.random() < .5 else 0}
    d["k1"] = f"{coat_n}|{hair}|{hair_style}"
    d["k2"] = f"{d['k1']}|{hat}|{accent_n}"
    d["k3"] = f"{d['k2']}|{skin}|{beard}|{d['robe']}"
    return d


def _block(t, name, d, g, role_key, role, era, region) -> str:
    parts = [f"{name}: round white head, thick black outline, dot eyes, no nose",
             f"{t['hair_style_text'][d['hair_style']]} ({d['hair_n']})" + (", full beard" if d["beard"] else ""),
             f"{d['skin_n']} skin tone", d["outfit"] + (", long garment to the ground" if d["robe"] else ""),
             f"{d['coat_n']} clothing with {d['accent_n']} " + (region["trim"] if region else "trim"),
             t["hat_text"][d["hat"]] + (f" ({d['hat_n']})" if d["hat"] else "")]
    if role and role.get("prop"):
        parts.append("with " + role["prop"])
    parts.append("thin black stick limbs with mitten hands")
    parts.append(f"{era['name'].replace('_', ' ')} era" + (f", {region['name'].replace('_', ' ')} setting" if region else ""))
    return ", ".join(parts)


def build_spec(title: str, scenes: list[dict[str, Any]], bible: dict[str, Any], production_id: str,
               registry_path: str | Path | None = None, tables: dict[str, Any] | None = None) -> dict[str, Any]:
    """Return the master spec for one production; persists fingerprints when registry_path is given."""
    t = tables or load_tables()
    texts = [str(s.get("text", "")) for s in scenes]
    if not texts or not any(x.strip() for x in texts):
        raise SpecError("cannot build a spec from an empty script")
    chars: dict[str, Any] = bible.get("characters") or {}
    names = list(chars)
    eras, hits = _contexts(t, texts)
    joined = " ".join(texts)
    by_region = {r["name"]: r for r in t["regions"]}
    all_hits = Counter(h for hs in hits for h in hs)
    script_region = by_region[all_hits.most_common(1)[0][0]] if all_hits else None

    # "Smith" next to "Edward Smith" is one person: the shorter name shares the longer name's look.
    toks = {n: {x.lower() for x in re.findall(r"[A-Za-z']+", n) if len(x) >= 3} for n in names}
    alias_of: dict[str, str] = {}
    for n in sorted(names, key=lambda k: len(toks[k])):
        owners = [m for m in names if m != n and len(toks[m]) > len(toks[n]) and toks[n] and toks[n] <= toks[m] and m not in alias_of]
        if owners:
            alias_of[n] = max(owners, key=lambda m: len(toks[m]))
    primaries = [n for n in names if n not in alias_of]
    extra: dict[str, list[str]] = {}
    for a_name, owner in alias_of.items():
        extra.setdefault(owner, []).append(a_name)
    aliases = _alias_map(primaries, extra)
    genders = _genders(texts, aliases) if primaries else {}

    reg = load_registry(registry_path)
    prods = reg["productions"]
    prods.pop(production_id, None)  # re-running a production replaces its own entry
    seen: list[set[str]] = [set(), set(), set()]
    for prod in prods.values():
        for fp in prod.get("cast", []):
            for i, k in enumerate(_KEYS):
                seen[i].add(fp.get(k, ""))
    mine: set[str] = set()
    fingerprints: list[dict[str, str]] = []
    cast: dict[str, Any] = {}

    for name in primaries:
        scene_ids = sorted(i for n in [name, *extra.get(name, [])] for i in chars[n].get("scenes", []) if 0 <= i < len(texts))
        first = scene_ids[0] if scene_ids else min(max(int(chars[name].get("first_scene", 0)), 0), len(texts) - 1)
        era = eras[first]
        rc = Counter(h for i in scene_ids for h in hits[i])
        region = by_region[rc.most_common(1)[0][0]] if rc else script_region
        role_key = _role_for(t, aliases[name], joined)
        if role_key is None and name == "Protagonist":
            m = t["_role_rx"].search(joined)
            role_key = t["_role_map"][m.group(1).lower()] if m else None
        role = t["roles"].get(role_key) if role_key else None
        rng = random.Random(int(hashlib.sha256(f"{production_id}|{name}".encode()).hexdigest(), 16))
        # strongest evidence first: role, honorific / first name, then pronouns (noisy: ships are "she"), then random
        g, g_source = (role or {}).get("gender"), "role"
        if not g:
            g, g_source = _name_gender(t, name, aliases[name], joined), "name"
        if not g:
            g, g_source = genders.get(name), "pronouns"
        if not g:
            g, g_source = rng.choice(("m", "f")), "random"
        d: dict[str, Any] = {}
        for n in range(500):
            d = _draw(t, rng, g, era, region, role)
            if n < 480:
                if d["k1"] in mine:
                    continue
                tier = 0 if n < 150 else 1 if n < 350 else 2
                if d[_KEYS[tier]] in seen[tier]:
                    continue
            break
        mine.add(d["k1"])
        fingerprints.append({"name": name, **{k: d[k] for k in _KEYS}})
        cast[name] = {
            "gender": g, "gender_source": g_source, "role": role_key, "era": era["name"],
            "region": region["name"] if region else None,
            "render": {"skin": d["skin"], "hair": d["hair"], "coat": d["coat"], "accent": d["accent"],
                       "height": d["height"], "build": d["build"], "hairStyle": d["hair_style"], "beard": d["beard"],
                       "accessory": d["accessory"], "hat": d["hat"], "hatColor": d["hat_color"], "robe": d["robe"]},
            "block": _block(t, name, d, g, role_key, role, era, region)}
    for name in names:  # aliases copy their owner's look (same person, same appearance)
        if name in alias_of:
            owner = cast[alias_of[name]]
            cast[name] = {**owner, "render": dict(owner["render"]), "alias_of": alias_of[name],
                          "block": owner["block"].replace(alias_of[name] + ":", name + ":", 1)}
    cast = {n: cast[n] for n in names}  # keep the story bible's order

    era_name = Counter(e["name"] for e in eras).most_common(1)[0][0]
    era_obj = next(e for e in t["eras"] if e["name"] == era_name)
    dark, warm = len(t["_dark"].findall(joined)), len(t["_warm"].findall(joined))
    mood = "dark" if dark > warm * 1.5 and dark else "warm" if warm > dark * 1.5 and warm else "mixed" if dark or warm else "neutral"
    doc = {"title": title, "production_id": production_id, "style": STYLE, "era": era_name,
           "region": script_region["name"] if script_region else "unspecified",
           "palette": (script_region or era_obj)["palette"], "mood": mood,
           "locations": list(bible.get("locations", [])), "cast": cast}
    if registry_path:
        prods[production_id] = {"title": title, "cast": fingerprints}
        while len(prods) > REGISTRY_LIMIT:
            prods.pop(next(iter(prods)))
        save_registry(registry_path, reg)
    return doc


def attach(shots: list[dict[str, Any]], spec: dict[str, Any]) -> list[dict[str, Any]]:
    """Return copies of shots with a ``cast_style`` map for the characters drawn in each shot."""
    cast = spec.get("cast", {})
    out = []
    for s in shots:
        d = dict(s)
        names = [n for n in (s.get("characters") or []) if n] or [s.get("subject") or "Protagonist"]
        style = {n: cast[n]["render"] for n in names if n in cast}
        if style:
            d["cast_style"] = style
        out.append(d)
    return out


def render_markdown(spec: dict[str, Any]) -> str:
    lines = [f"# Master spec: {spec['title']}", "", f"- Era: {spec['era'].replace('_', ' ')}",
             f"- Region: {spec['region'].replace('_', ' ')}", f"- Palette: {spec['palette']}",
             f"- Mood: {spec['mood']}", f"- Locations: {', '.join(spec['locations']) or 'n/a'}", "",
             "## Style lock (identical for every script)", "", spec["style"], "", "## Cast (unique to this script)", ""]
    for name, c in spec["cast"].items():
        lines += [f"### {name}", f"- gender: {c['gender']} ({c['gender_source']}), role: {c['role'] or 'none'}",
                  f"- prompt block: {c['block']}", ""]
    return "\n".join(lines)


# ----------------------------------------------------------------------------- CLI
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Generate a per-script master spec without rendering.")
    ap.add_argument("script")
    ap.add_argument("--plan")
    ap.add_argument("--out", default="spec_out")
    ap.add_argument("--registry", default="cinema_work/spec_registry.json")
    ap.add_argument("--no-register", action="store_true", help="do not record this cast in the registry")
    a = ap.parse_args(argv)
    try:
        from . import story
        from .orchestrator import _load
        scenes, pchars, title, _ = _load(a.script, a.plan)
        scenes, bible = story.analyze(scenes, pchars)
        data = Path(a.script).read_bytes() + (Path(a.plan).read_bytes() if a.plan else b"")
        pid = hashlib.sha256(data).hexdigest()[:16]
        doc = build_spec(title, scenes, bible, pid, None if a.no_register else a.registry)
        out = Path(a.out)
        out.mkdir(parents=True, exist_ok=True)
        (out / "spec.json").write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")
        (out / "master_spec.md").write_text(render_markdown(doc), encoding="utf-8")
    except (SpecError, ValueError, OSError) as exc:
        print(f"[spec] ERROR: {exc}", file=sys.stderr)
        return 2
    print(f"[spec] {doc['era']}/{doc['region']}/{doc['mood']}, {len(doc['cast'])} cast -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
