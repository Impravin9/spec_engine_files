"""Script text cleaning."""
from __future__ import annotations

import re

_LABEL = re.compile(r"^\s*[\[(]?\s*(?:scene|part|chapter|act)\s*\d+\s*[\])]?\s*[:.\-–—]?\s*", re.I)


def clean(raw: str) -> tuple[str, str]:
    """Return (title, body). Title is the first short heading-like line, else ''."""
    raw = raw.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    lines = [ln for ln in raw.split("\n")]
    title = ""
    for i, ln in enumerate(lines):
        if ln.strip():
            s = ln.strip()
            if s.startswith("#") or (len(s) <= 90 and not s.endswith((".", "!", "?", ",", ";"))):
                title = re.sub(r"^#+\s*", "", s).strip(" *_")
                lines = lines[i + 1:]
            break
    out = []
    for ln in lines:
        ln = re.sub(r"^#+\s*", "", ln.strip())
        ln = _LABEL.sub("", ln).replace("**", "").replace("__", "").strip()
        out.append(ln)
    body = re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip()
    return title.title() if title.isupper() else title, body
