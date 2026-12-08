from datetime import datetime, timezone
from unittest.mock import Mock

from rss_to_wp import cli
from rss_to_wp.config import FeedConfig
from rss_to_wp.feeds.filter import weather_issue_label


def test_jackson_source_date_and_chicago_midnight():
    now = datetime(2026, 12, 8, 13, 0, tzinfo=timezone.utc)
    storm = 'A tornado watch has been issued until 1 PM CST.'
    assert weather_issue_label({'published': 'Sun, 06 Dec 2026 12:59:32 +0000'}, storm, now) is None
    assert weather_issue_label({'updated': now.isoformat()}, storm, now) is None
    assert weather_issue_label({'published': '2026-12-08T05:59:00Z'}, 'Weather outlook', now) is None
    assert weather_issue_label({'published': '2026-12-08T10:15:00Z'}, storm, now) is None
    assert weather_issue_label({'published': '2026-12-08T12:45:00Z'}, storm, now) == 'Dec 8, 2026 at 6:45 AM CST'
    assert weather_issue_label({'published': '2026-12-08T10:15:00Z'}, 'Weekend temperatures', now)
    assert weather_issue_label({'published': '2026-12-08T13:01:00Z'}, storm, now) is None


def test_direct_entry_does_not_rewrite_expired_weather():
    rewriter = Mock()
    item = dict(title='Flood warning', summary='Heavy rain is moving through the Jackson metro.', published='2020-12-06T12:00:00Z')
    config = FeedConfig(name='NWS Jackson', url='https://example.com/rss', nws_bulletins=True)
    assert cli.process_entry(item, config, Mock(), rewriter, Mock(), False, Mock()) is None
    rewriter.rewrite.assert_not_called()
