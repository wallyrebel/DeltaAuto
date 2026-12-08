"""RSS entry filtering by date and count."""

from __future__ import annotations

import hashlib
import re
from calendar import timegm
from datetime import date, datetime, timedelta
from time import struct_time
from typing import Any, Optional

import pendulum

from rss_to_wp.utils import get_logger

logger = get_logger("feeds.filter")


def weather_issue_label(entry: dict, text: str, now: datetime | None = None) -> str | None:
    """Date NWS social bulletins at original issuance and hold stale or undated entries."""
    # Feed refreshes and edits are not new issuances. Never use updated/created here.
    published = parse_entry_date({k: entry[k] for k in ("published_parsed", "published") if k in entry})
    if published is None:
        return None
    central = pendulum.timezone("America/Chicago")
    issued = published.astimezone(central)
    current = now.astimezone(central) if now is not None else pendulum.now(central)
    age = current.timestamp() - issued.timestamp()
    if age < 0 or issued.date() != current.date():
        return None
    # Short-fuse hazard guidance can change within a single weather shift.
    hazards = r"\b(?:tornado\w*|tornadic|flash flood\w*|severe (?:weather|storm\w*|thunderstorm\w*)|watch|warning|advisory|damaging wind\w*)\b"
    if age > 3600 and re.search(hazards, text, re.I):
        return None
    return f"{issued:%b} {issued.day}, {issued:%Y} at {issued:%I:%M %p %Z}".replace("at 0", "at ")


def expired_daytime_wind_advisory(content: str, published: datetime | None, today: date) -> bool:
    """Resolve the target day of the agencies' single-day advisory bulletin."""
    if published is None:
        return False
    bulletin = re.fullmatch(
        r"[^\w]*wind gusts [^.]+? during the daytime (today|Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)"
        r"(?:, with a wind advisory in effect into early evening|, especially for areas [^.]+? where a wind advisory is in effect)\."
        r"(?:\s*Be sure to secure any outdoor decorations or loose objects\.)?"
        r"(?:\s*Tree limbs and weak trees could be downed\.)?",
        content.strip(), re.I,
    )
    if not bulletin:
        return False
    issue_day = pendulum.instance(published).in_timezone("America/Chicago").date()
    target = bulletin[1].lower()
    if target == "today":
        return issue_day < today
    weekdays = ("monday","tuesday","wednesday","thursday","friday","saturday","sunday")
    target_day = issue_day + timedelta(days=(weekdays.index(target) - issue_day.weekday()) % 7)
    return target_day < today


def expired_game_day_cheer(content: str, published: datetime | None) -> bool:
    """A same-day game sendoff stops being a preview at midnight in Mississippi."""
    if published is None:
        return False
    local_day = pendulum.instance(published).in_timezone("America/Chicago").date()
    if local_day >= pendulum.today("America/Chicago").date():
        return False
    # Match a single sendoff, optionally followed by a team cheer. Leave
    # substantive additional sentences and multi-day schedules to the editor.
    return bool(re.fullmatch(
        r"good luck\b(?=[^.!?]*\b(?:tonight|today|this evening)\b)"
        r"(?=[^.!?]*\b(?:game|match|meet|tournament)\b)"
        r"(?![^.!?]*\b(?:tomorrow|next|results?|score[ds]?|postponed|rescheduled)\b)"
        r"[^.!?]+[.!?]*(?:\s+go\s+[\w ’'-]+[.!?]*)?",
        content.strip(), re.IGNORECASE,
    ))


def parse_entry_date(entry: dict[str, Any]) -> Optional[datetime]:
    """Parse the publication date from an RSS entry.

    Tries multiple date fields in order of preference.

    Args:
        entry: RSS entry dictionary.

    Returns:
        Datetime object or None if no date found.
    """
    date_fields = [
        "published_parsed",
        "updated_parsed",
        "created_parsed",
    ]

    for field in date_fields:
        if field in entry and entry[field]:
            try:
                time_struct: struct_time = entry[field]
                # feedparser returns these tuples in UTC, even on non-UTC hosts.
                timestamp = timegm(time_struct)
                return datetime.fromtimestamp(timestamp, tz=pendulum.UTC)
            except (TypeError, ValueError, OverflowError):
                continue

    # Try string date fields
    string_fields = ["published", "updated", "created"]
    for field in string_fields:
        if field in entry and entry[field]:
            try:
                return pendulum.parse(entry[field])
            except Exception:
                continue

    return None


def is_within_window(
    entry_date: datetime,
    hours: int = 48,
    timezone: str = "UTC",
) -> bool:
    """Check if entry date is within the time window.

    Args:
        entry_date: Entry publication date.
        hours: Number of hours for the window (default 48).
        timezone: Timezone for calculations.

    Returns:
        True if entry is within the window.
    """
    tz = pendulum.timezone(timezone)
    now = pendulum.now(tz)
    cutoff = now.subtract(hours=hours)

    # Convert entry_date to pendulum for comparison
    entry_pendulum = pendulum.instance(entry_date)

    return entry_pendulum >= cutoff


def pick_entries(
    entries: list[dict[str, Any]],
    max_count: int = 5,
    hours_window: int = 48,
    timezone: str = "UTC",
) -> list[dict[str, Any]]:
    """Filter and sort entries by date, returning newest first.

    Strict 48-hour enforcement: entries outside window are skipped.

    Args:
        entries: List of RSS entry dictionaries.
        max_count: Maximum entries to return.
        hours_window: Time window in hours (strictly enforced).
        timezone: Timezone for date calculations.

    Returns:
        List of filtered entries, newest first.
    """
    valid_entries: list[tuple[datetime, dict[str, Any]]] = []

    for entry in entries:
        # Get entry link for logging
        link = entry.get("link", "unknown")

        # Parse date
        entry_date = parse_entry_date(entry)
        if entry_date is None:
            logger.debug("skipping_no_date", link=link)
            continue

        # Check if within window (strict enforcement)
        if not is_within_window(entry_date, hours_window, timezone):
            logger.debug(
                "skipping_outside_window",
                link=link,
                entry_date=str(entry_date),
                hours_window=hours_window,
            )
            continue

        # Validate has link
        if not entry.get("link"):
            logger.debug("skipping_no_link", title=entry.get("title", "unknown"))
            continue

        valid_entries.append((entry_date, entry))

    # Sort by date descending (newest first)
    valid_entries.sort(key=lambda x: x[0], reverse=True)

    # Take top N
    result = [entry for _, entry in valid_entries[:max_count]]

    logger.info(
        "entries_filtered",
        total=len(entries),
        valid=len(valid_entries),
        selected=len(result),
    )

    return result


def generate_entry_key(entry: dict[str, Any], feed_url: str) -> str:
    """Generate a unique key for deduplication.

    Priority:
    1. entry.id / guid
    2. entry.link
    3. hash of (title + date + feed_url)

    Args:
        entry: RSS entry dictionary.
        feed_url: URL of the source feed.

    Returns:
        Unique string key for the entry.
    """
    # Try guid/id first
    if "id" in entry and entry["id"]:
        return f"id:{entry['id']}"

    if "guid" in entry and entry["guid"]:
        return f"guid:{entry['guid']}"

    # Try link
    if "link" in entry and entry["link"]:
        return f"link:{entry['link']}"

    # Fall back to hash
    title = entry.get("title", "")
    date_str = ""
    entry_date = parse_entry_date(entry)
    if entry_date:
        date_str = entry_date.isoformat()

    hash_input = f"{title}|{date_str}|{feed_url}"
    hash_value = hashlib.sha256(hash_input.encode()).hexdigest()[:32]

    return f"hash:{hash_value}"
