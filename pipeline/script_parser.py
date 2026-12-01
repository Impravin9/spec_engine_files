"""Script text cleaning."""
from __future__ import annotations

import re

_LABEL = re.compile(r"^\s*[\[(]?\s*(?:scene|part|chapter|act)\s*\d+\s*[\])]?\s*[:.\-–—]?\s*", re.I)


_MONTH_NAMES = (
    "January|February|March|April|May|June|July|August|September|October|November|December"
)
_DATE_ONLY = re.compile(
    r"^(?:(?:" + _MONTH_NAMES + r")\s+\d{1,2}(?:st|nd|rd|th)?[,]?\s+\d{4}|"
    r"\d{1,2}\s+(?:" + _MONTH_NAMES + r")\s+\d{4}|"
    r"(?:" + _MONTH_NAMES + r")\s+\d{1,2}(?:st|nd|rd|th)?[,]?\s+\d{4}"
    r"\s*[–—-]\s*(?:" + _MONTH_NAMES + r")\s+\d{1,2}(?:st|nd|rd|th)?[,]?\s+\d{4}|"
    r"\d{1,2}\s+(?:" + _MONTH_NAMES + r")\s+\d{4}"
    r"\s*[–—-]\s*\d{1,2}\s+(?:" + _MONTH_NAMES + r")\s+\d{4}|"
    r"\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{4})\.?$",
    re.I,
)

def merge_date_context(paragraphs: list[str]) -> list[str]:
    """Attach standalone date headings to their narrative instead of creating date-only scenes."""
    merged: list[str] = []
    i = 0
    while i < len(paragraphs):
        current = re.sub(r"\s+", " ", paragraphs[i]).strip()
        if _DATE_ONLY.fullmatch(current):
            if i + 1 < len(paragraphs):
                following = re.sub(r"\s+", " ", paragraphs[i + 1]).strip()
                if following:
                    merged.append(f"{current} {following}")
                    i += 2
                    continue
            elif merged:
                merged[-1] = f"{merged[-1]} {current}"
                i += 1
                continue
        merged.append(current)
        i += 1
    return merged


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
