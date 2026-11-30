from email.utils import parsedate_to_datetime
from datetime import date
from unittest.mock import patch

import pendulum
import pytest

from rss_to_wp.feeds.filter import expired_daytime_wind_advisory, expired_game_day_cheer, parse_entry_date


CAPTION = ("Good Luck to the SP Tigers as they travel to Warren Central tonight "
           "for the State Championship North Half game in Vicksburg. GO TIGERS!")
STAMP = parsedate_to_datetime("Fri, 27 Nov 2026 15:55:04 +0000")


@pytest.mark.parametrize("day,as_of,suffix,expired", [
    ("today", 27, "", False), ("today", 28, "", True),
    ("Sunday", 28, "", False), ("Sunday", 29, "", False), ("Sunday", 30, "", True),
    ("today", 30, " The advisory now extends into Monday.", False),
])
def test_daytime_wind_advisory(day, as_of, suffix, expired):
    bulletin = (f"🍃Wind gusts up to 35-45 mph are expected areawide during the daytime {day}, "
                "with a Wind Advisory in effect into early evening. Be sure to secure any outdoor "
                "decorations or loose objects. Tree limbs and weak trees could be downed.")
    assert expired_daytime_wind_advisory(bulletin+suffix, STAMP, date(2026, 11, as_of)) == expired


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
