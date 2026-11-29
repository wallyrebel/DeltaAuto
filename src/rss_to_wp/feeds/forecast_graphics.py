"""Identify exact same-day reposts of a single NWS caption and graphic."""

from __future__ import annotations

from datetime import datetime
from hashlib import sha256
import json
from zoneinfo import ZoneInfo

from bs4 import BeautifulSoup


def single_graphic(entry: dict, content: str) -> str | None:
    media = entry.get("media_content") or []
    if len(media) != 1 or media[0].get("medium") != "image":
        return None
    url = media[0].get("url", "")
    if not url.startswith("https://"):
        return None
    # A link, album or additional attachment may contain an important update.
    if any(
        link.get("rel") != "alternate" or link.get("href") != entry.get("link")
        for link in entry.get("links", [])
    ):
        return None
    if any(thumb.get("url") != url for thumb in entry.get("media_thumbnail", [])):
        return None
    markup = BeautifulSoup(content, "html.parser")
    for tag in markup.find_all(True):
        if tag.name == "img":
            if tag.get("src") != url or set(tag.attrs) != {"src"}:
                return None
        elif tag.name not in {"br", "p", "div"} or tag.attrs:
            return None
    return url


def graphic_key(feed_url: str, published: datetime, title: str, caption: str, image: bytes) -> str:
    local_day = published.astimezone(ZoneInfo("America/Chicago")).date().isoformat()
    fields = [feed_url, local_day, title, caption, sha256(image).hexdigest()]
    return sha256(json.dumps(fields, ensure_ascii=False).encode("utf-8")).hexdigest()
