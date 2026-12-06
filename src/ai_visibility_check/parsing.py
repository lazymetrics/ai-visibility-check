"""Heuristic parsing of answer text: mentions, list position, competitors, URLs.

There is no real NER here. Competitor extraction is deliberately conservative:

* If the answer contains a list (numbered preferred, else bulleted) with at least two
  vendor-looking items, the *head* of each top-level item is used as a vendor name
  (bold text, or the words before ``:`` / ``-`` / ``(``).
* Otherwise, title-cased phrases (up to 3 words) from the prose are used, minus a
  stoplist of generic words, minus single words that also appear in lowercase.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

from .models import Citation, EngineAnswer, QueryResult

_LIST_RE = re.compile(r"^(?P<indent>[ \t]*)(?P<marker>\d+[.)]|[-*•+])[ \t]+(?P<body>\S.*)$")
_LINK_RE = re.compile(r"\[([^\]]+)\]\([^)]*\)")
_BOLD_RE = re.compile(r"^(?:\*\*|__)(.+?)(?:\*\*|__)")
_SEP_RE = re.compile(r"\s[-–—]\s|:|\(|\s[–—]\s")
_CAND_RE = re.compile(r"\b[A-Z][A-Za-z0-9&+.\-]*(?:[ \t]+[A-Z][A-Za-z0-9&+.\-]*){0,2}")
_URL_RE = re.compile(r"https?://[^\s<>\"'\])]+")

STOPWORDS: frozenset[str] = frozenset(
    w.lower()
    for w in """
A An The This That These Those It Its I We You They He She Our Your Their If For In On At
Of To And Or But So As By With From Not No Yes Is Are Was Were Be Been Can Could Should Would
May Might Will Best Top Overview Summary Conclusion Here Some Many Most More Other Others
Another Each Both Also However Additionally Overall Note Notes Pros Cons Price Pricing Features
Feature Key Sure Certainly Absolutely Ultimately Consider Choose Depends Depending Based
Popular Leading Good Great Free Paid Premium Enterprise Small Large Medium Business Businesses
Startups Startup Teams Team Tools Tool Software Platform Platforms Options Option Alternatives
Alternative Recommendation Recommendations Comparison Review Reviews Best-for Ideal Use Using
Whether When Where What Which Who Why How While Although Though Since Because After Before
Monday Tuesday Wednesday Thursday Friday Saturday Sunday January February March April June July
August September October November December Sources Source Note: Tip Tips Disclaimer
CRM SEO AI ROI SaaS API FAQ USD USA UK EU B2B B2C SMB SMBs HR PM
""".split()
)


def brand_pattern(brand: str) -> re.Pattern[str]:
    """Case-insensitive, word-boundary-aware pattern for ``brand``.

    Spaces inside the brand also match hyphens/underscores/nothing ("Hub Spot" ~ "HubSpot").
    "Ace" never matches "Acme" (and "Acme" never matches "Acmeify").
    """
    parts = [re.escape(p) for p in brand.strip().split()]
    if not parts:
        raise ValueError("brand must not be empty")
    return re.compile(r"(?<!\w)" + r"[\s\-_]*".join(parts) + r"(?!\w)", re.IGNORECASE)


def mentions_brand(text: str, brand: str) -> bool:
    return brand_pattern(brand).search(text) is not None


def _clean(text: str) -> str:
    return _LINK_RE.sub(r"\1", text)


def _name_like(word: str) -> bool:
    w = word.strip("*_`")
    if not w:
        return False
    return w[0].isupper() or w[0].isdigit() or "." in w or any(c.isupper() for c in w[1:])


def _item_head(body: str) -> str | None:
    body = _clean(body).strip()
    bold = _BOLD_RE.match(body)
    if bold:
        head = bold.group(1)
        head = _SEP_RE.split(head)[0]
    else:
        head = _SEP_RE.split(body)[0]
        words = head.split()
        if not words or len(words) > 4 or not all(_name_like(w) for w in words):
            return None
    head = head.strip(" *_`:.-–—\"'")
    if not head or len(head.split()) > 5 or head.lower() in STOPWORDS:
        return None
    return head


def list_items(text: str) -> list[str]:
    """Top-level list item bodies (numbered list preferred over bullets)."""
    rows: list[tuple[int, bool, str]] = []
    for line in text.splitlines():
        m = _LIST_RE.match(line)
        if m:
            indent = len(m.group("indent").expandtabs(4))
            rows.append((indent, m.group("marker")[0].isdigit(), m.group("body")))
    numbered = [r for r in rows if r[1]]
    chosen = numbered if len(numbered) >= 2 else [r for r in rows if not r[1]]
    if not chosen:
        return []
    top = min(r[0] for r in chosen)
    return [r[2] for r in chosen if r[0] == top]


def _prose_candidates(text: str, exclude: Iterable[str] = ()) -> list[tuple[str, int]]:
    """Title-cased phrases with their start offsets, in order of appearance."""
    excl = {e.lower() for e in exclude}
    out: list[tuple[str, int]] = []
    for m in _CAND_RE.finditer(text):
        words = [w.strip(".-&+") if not w.endswith("++") else w for w in m.group(0).split()]
        words = [w for w in words if w]
        while words and words[0].lower() in STOPWORDS | excl:
            words.pop(0)
        while words and words[-1].lower() in STOPWORDS | excl:
            words.pop()
        if not words:
            continue
        phrase = " ".join(words)
        if len(words) == 1:
            w = words[0]
            camel = any(c.isupper() for c in w[1:]) or any(c.isdigit() for c in w) or "." in w
            if not camel and re.search(rf"(?<![A-Za-z]){re.escape(w.lower())}(?![A-Za-z])", text):
                continue  # also appears in lowercase -> common word
        out.append((phrase, m.start()))
    return out


def _dedupe(names: Iterable[str]) -> list[str]:
    result: list[str] = []
    for name in names:
        low = name.lower()
        if any(low == r.lower() or low in r.lower() or r.lower() in low for r in result):
            continue
        result.append(name)
    return result


def extract_competitors(text: str, brand: str, exclude: Iterable[str] = ()) -> list[str]:
    """Likely competitor names in order of appearance, excluding ``brand``."""
    pattern = brand_pattern(brand)
    excl = {e.lower() for e in exclude}
    heads = [h for h in (_item_head(b) for b in list_items(text)) if h]
    if len(heads) >= 2:
        names = heads
    else:
        names = [p for p, _ in _prose_candidates(text, exclude)]
    names = [n for n in names if not pattern.search(n) and n.lower() not in excl]
    return _dedupe(names)


def find_position(text: str, brand: str) -> int | None:
    """1-based rank of ``brand`` among named vendors, or ``None`` if unclear.

    Uses the first list item mentioning the brand; with no list, falls back to the order of
    first appearance among title-cased names (needs at least two distinct names).
    """
    pattern = brand_pattern(brand)
    if not pattern.search(text):
        return None
    items = list_items(text)
    if len(items) >= 2:
        for idx, body in enumerate(items, start=1):
            if pattern.search(body):
                return idx
    m = pattern.search(text)
    assert m is not None
    before = _dedupe(p for p, off in _prose_candidates(text) if off < m.start())
    before = [b for b in before if not pattern.search(b)]
    others = _dedupe(p for p, _ in _prose_candidates(text) if not pattern.search(p))
    if not others:
        return None
    return len(before) + 1


def extract_urls(text: str) -> list[str]:
    seen: list[str] = []
    for m in _URL_RE.finditer(text):
        url = m.group(0).rstrip(".,;:!?")
        if url not in seen:
            seen.append(url)
    return seen


def make_excerpt(text: str, brand: str, width: int = 240) -> str:
    """Short whitespace-collapsed snippet, centred on the brand mention when present."""
    flat = " ".join(text.split())
    if len(flat) <= width:
        return flat
    m = brand_pattern(brand).search(flat)
    start = max(0, m.start() - width // 3) if m else 0
    snippet = flat[start : start + width].strip()
    return ("…" if start else "") + snippet + "…"


def analyze_answer(
    *,
    brand: str,
    query: str,
    engine: str,
    answer: EngineAnswer,
    exclude: Iterable[str] = (),
) -> QueryResult:
    """Turn a raw engine answer into a :class:`QueryResult`."""
    text = answer.text
    mentioned = mentions_brand(text, brand)
    citations = list(answer.citations)
    known = {c.url for c in citations}
    citations += [Citation(u, "text") for u in extract_urls(text) if u not in known]
    return QueryResult(
        query=query,
        engine=engine,
        mentioned=mentioned,
        position=find_position(text, brand) if mentioned else None,
        competitors=extract_competitors(text, brand, exclude),
        citations=citations,
        excerpt=make_excerpt(text, brand),
        model=answer.model,
    )
