"""HTML -> clean text extraction with BeautifulSoup."""
from __future__ import annotations

import re
from typing import Any

from bs4 import BeautifulSoup


_PARSERS = ("lxml", "html.parser")


def _make_soup(html: str) -> BeautifulSoup:
    for parser in _PARSERS:
        try:
            return BeautifulSoup(html, parser)
        except Exception:  # noqa: BLE001
            continue
    # ultimate fallback
    return BeautifulSoup(html, "html.parser")


_STRIP_TAGS = ("script", "style", "nav", "footer", "aside", "form", "noscript")
_WS_RE = re.compile(r"\s+")


def extract(html: str, url: str = "") -> dict[str, Any]:
    soup = _make_soup(html or "")

    for tag_name in _STRIP_TAGS:
        for tag in soup.find_all(tag_name):
            tag.decompose()

    title = None
    if soup.title and soup.title.string:
        title = soup.title.string.strip()
    elif soup.find("h1"):
        h1 = soup.find("h1")
        title = h1.get_text(strip=True) if h1 else None

    parts: list[str] = []
    for tag in soup.find_all(["h1", "h2", "h3", "p"]):
        txt = tag.get_text(" ", strip=True)
        if txt:
            parts.append(txt)

    text = "\n".join(parts).strip()
    text = _WS_RE.sub(" ", text.replace("\n", " ")).strip()

    lang_hint = None
    html_tag = soup.find("html")
    if html_tag and html_tag.get("lang"):
        lang_hint = str(html_tag.get("lang")).split("-")[0].lower()

    return {"title": title, "text": text, "lang_hint": lang_hint}
