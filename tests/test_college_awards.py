from unittest.mock import Mock, patch

import pytest

from rss_to_wp.feeds.college_recaps import recap_text


@pytest.mark.parametrize(("host", "headline", "accepted"), [
    ("gostatesmen.com", "Horace Earns Gulf South Conference Player of the Week", True),
    ("mvsusports.com", "Stevens Named SWAC Defensive Player of the Year, Earns First-Team Honors", True),
    ("mvsusports.com", "Stevens Named SWAC Defensive Player of the Year Finalist", False),
    ("gostatesmen.com", "Tickets available for Gulf South Conference Player of the Year banquet", False),
])
def test_official_award_release(host, headline, accepted):
    story_url = f"https://{host}/news/2026/12/1/team-award.aspx"
    release = "Verified conference results for this season. " * 12
    html = (
        f'<link rel="canonical" href="{story_url}">'
        f'<article aria-label="Main Story"><h1>{headline}</h1>'
        f'<div class="sidearm-story-template-text">{release}</div></article>'
    )
    with patch("rss_to_wp.feeds.college_recaps.requests.get", return_value=Mock(status_code=200, content=html.encode())):
        assert bool(recap_text(f"https://{host}/rss.aspx", story_url)) == accepted
