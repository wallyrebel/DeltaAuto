"""RSS feed parsing."""

from __future__ import annotations

from typing import Any, Optional
from datetime import datetime
from zoneinfo import ZoneInfo
import re

import feedparser
import requests
from feedparser.exceptions import CharacterEncodingOverride, NonXMLContentType

from rss_to_wp.utils import get_logger
from rss_to_wp.feeds.filter import expired_daytime_wind_advisory, parse_entry_date
from rss_to_wp.source_content import clean_source_content

logger = get_logger("feeds.parser")

WIND_ADVISORY_FEEDS = {
    "https://fetchrss.com/feed/1vcaujD2G3c21vhTvP4821K6.rss",
    "https://fetchrss.com/feed/1vcaujD2G3c21vcetH3lhGws.rss",
}
CLEVELAND_CITY_FEED = "https://fetchrss.com/feed/1vcaujD2G3c21vhTtJ3ZGC3e.rss"


def current_cleveland_notices(entries):
    """Keep the city's reopening update when it includes the earlier closure in full."""
    reports = []
    for entry in entries:
        issued = parse_entry_date({key: entry[key] for key in ("published_parsed", "published") if key in entry})
        text = clean_source_content(get_entry_content(entry)).casefold()
        reports.append((entry, issued, text))
    reopenings = [(stamp, text) for _, stamp, text in reports if stamp and re.match(
        r"(?:the )?(?:intersection|road|street)\b[^.!?]+?\b(?:has reopened|is now open) to (?:all )?traffic\b", text
    )]
    current = []
    for entry, issued, text in reports:
        if (issued and "will be closed" in text and
                any(stamp > issued and update.endswith(text) and update != text for stamp, update in reopenings)):
            logger.info("city_closure_superseded_by_reopening", source=get_entry_link(entry))
            continue
        current.append(entry)
    return current


def parse_feed(url: str) -> Optional[dict[str, Any]]:
    """Parse an RSS/Atom feed from URL.

    Args:
        url: URL of the RSS feed.

    Returns:
        Parsed feed dictionary or None if parsing failed.
    """
    logger.info("parsing_feed", url=url)

    try:
        response = requests.get(url, timeout=(10, 30), headers={"User-Agent": feedparser.USER_AGENT})
        response.raise_for_status()
        headers = {key.lower(): value for key, value in response.headers.items()}
        headers.setdefault("content-location", response.url)
        headers.setdefault("content-type", "application/xml")
        feed = feedparser.parse(response.content, response_headers=headers)
        header_warning = isinstance(feed.get("bozo_exception"), (CharacterEncodingOverride, NonXMLContentType))
        if not feed.version or (feed.bozo and not feed.entries and not header_warning):
            logger.error("feed_invalid", url=url)
            return None

        # Check for parsing errors
        if feed.bozo and feed.bozo_exception:
            logger.warning(
                "feed_parse_warning",
                url=url,
                error=str(feed.bozo_exception),
            )
            # Continue anyway - feedparser often recovers

        if url == CLEVELAND_CITY_FEED:
            feed.entries = current_cleveland_notices(feed.entries)
        if url in WIND_ADVISORY_FEEDS:
            today = datetime.now(ZoneInfo("America/Chicago")).date()
            feed.entries = [entry for entry in feed.entries if not expired_daytime_wind_advisory(
                clean_source_content(get_entry_content(entry)), parse_entry_date(entry), today
            )]
        if not feed.entries:
            logger.info("feed_empty", url=url)
            return feed

        logger.info(
            "feed_parsed",
            url=url,
            entry_count=len(feed.entries),
            feed_title=feed.feed.get("title", "Unknown"),
        )

        return feed

    except Exception as e:
        logger.error("feed_parse_error", url=url, error=str(e))
        return None


def get_entry_content(entry: dict[str, Any]) -> str:
    """Extract the best available content from an RSS entry.

    Prefers full content over summary.

    Args:
        entry: RSS entry dictionary.

    Returns:
        Content string (may be HTML).
    """
    # Try content first (usually full article)
    if "content" in entry and entry["content"]:
        # content is usually a list
        contents = entry["content"]
        if isinstance(contents, list) and len(contents) > 0:
            return contents[0].get("value", "")

    # Fall back to summary
    if "summary" in entry:
        return entry.get("summary", "")

    # Last resort: description
    return entry.get("description", "")


def get_entry_link(entry: dict[str, Any]) -> Optional[str]:
    """Get the link URL from an RSS entry.

    Args:
        entry: RSS entry dictionary.

    Returns:
        Link URL or None.
    """
    # Direct link attribute
    if "link" in entry and entry["link"]:
        return entry["link"]

    # Links list
    if "links" in entry and entry["links"]:
        for link in entry["links"]:
            if link.get("rel") == "alternate" or link.get("type") == "text/html":
                return link.get("href")
        # Return first link as fallback
        return entry["links"][0].get("href")

    return None


def get_entry_title(entry: dict[str, Any]) -> str:
    """Get the title from an RSS entry.

    Args:
        entry: RSS entry dictionary.

    Returns:
        Title string.
    """
    return entry.get("title", "Untitled")
