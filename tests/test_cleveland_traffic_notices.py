from datetime import datetime, timedelta, timezone

import pytest

from rss_to_wp.feeds.parser import current_cleveland_notices


@pytest.mark.parametrize("reverse", [True, False])
def test_newer_reopening_supersedes_only_the_quoted_closure(reverse):
    stamp = datetime(2026, 12, 8, 14, tzinfo=timezone.utc)
    text = "Hello Cleveland! The intersection of A and B will be closed for the remainder of the day."
    old = {"summary": text, "published_parsed": stamp.utctimetuple()}
    unrelated = {**old, "summary": text.replace("A and B", "D and E")}
    update = {"summary": "<p>The intersection of A and B has reopened to all traffic.</p><p>" + text + "</p>",
              "published_parsed": (stamp + timedelta(hours=6)).utctimetuple()}
    future = {**old, "published_parsed": (stamp + timedelta(days=1)).utctimetuple()}
    undated = {"summary": text, "updated_parsed": stamp.utctimetuple()}
    entries = [old, update, unrelated, future, undated]
    if reverse:
        entries.reverse()
    assert current_cleveland_notices(entries) == [entry for entry in entries if entry is not old]
