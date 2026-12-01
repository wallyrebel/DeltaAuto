from unittest.mock import Mock, patch
from io import BytesIO

import pytest
from PIL import Image

from rss_to_wp.feeds.college_recaps import recap_text
from rss_to_wp import cli
from rss_to_wp.config import FeedConfig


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


def test_college_release_uses_its_own_graphic(monkeypatch):
    stock = Mock()
    monkeypatch.setattr(cli, "find_fallback_image", stock)
    title = "Delta State guard earns conference basketball award"
    body = "The conference recognized the Delta State guard for his scoring and rebounding in two games last week."
    rewriter, wp = Mock(), Mock()
    rewriter.rewrite.return_value = {"headline": title, "body": "<p>" + body + "</p>"}
    wp.create_post.return_value = {"id": 1, "link": "https://example.org/story"}
    wp.upload_media.return_value = 2
    item = {"title": title, "summary": body, "link": "https://gostatesmen.com/news/2026/12/1/team-award.aspx"}
    cli.process_entry(item, FeedConfig(name="Delta State", url="https://gostatesmen.com/rss.aspx"),
                      Mock(), rewriter, wp, False, Mock())
    uploaded = wp.upload_media.call_args.kwargs
    assert uploaded["alt_text"] == title and Image.open(BytesIO(uploaded["image_bytes"])).size == (1200, 675)
    assert wp.create_post.call_args.kwargs["featured_media_id"] == 2
    stock.assert_not_called()
