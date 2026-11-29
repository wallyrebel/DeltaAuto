from email.utils import parsedate_to_datetime
from unittest.mock import patch

import pendulum
import pytest

from rss_to_wp.feeds.filter import expired_game_day_cheer, parse_entry_date


CAPTION = ("Good Luck to the SP Tigers as they travel to Warren Central tonight "
           "for the State Championship North Half game in Vicksburg. GO TIGERS!")
STAMP = parsedate_to_datetime("Fri, 27 Nov 2026 15:55:04 +0000")


@pytest.mark.parametrize(("current", "expired"), [
    ("2026-11-28T05:59:00Z", False),  # Still Friday evening in Mississippi.
    ("2026-11-28T06:00:00Z", True),
])
def test_game_night_uses_chicago_date(current, expired):
    local_now = pendulum.parse(current).in_timezone("America/Chicago")
    with patch("rss_to_wp.feeds.filter.pendulum.today", return_value=local_now):
        assert expired_game_day_cheer(CAPTION, STAMP) is expired
        assert not expired_game_day_cheer(CAPTION + " Tickets for the next round go on sale Monday.", STAMP)
        assert not expired_game_day_cheer("South Panola won the game tonight, 24–21.", STAMP)
        assert not expired_game_day_cheer(CAPTION.replace("tonight", "tomorrow"), STAMP)


def test_feedparser_timestamp_is_utc():
    assert parse_entry_date({"published_parsed": STAMP.utctimetuple()}) == STAMP
