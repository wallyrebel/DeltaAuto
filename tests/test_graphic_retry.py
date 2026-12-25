from io import BytesIO
from unittest.mock import Mock

import pytest
import requests
from PIL import Image

from rss_to_wp.images import downloader


URL = "https://raw.githubusercontent.com/wallyrebel/MississippiNewsGroup/main/data/public-records/report.png"


def response(status, content=b""):
    r = requests.Response()
    r.status_code = status
    r._content = content
    r._content_consumed = True
    r.headers["Content-Type"] = "image/png"
    r.close = Mock()
    return r


@pytest.mark.parametrize("status", [502, 503, 504])
def test_preserves_original_graphic_after_transient_failure(monkeypatch, status):
    data = BytesIO()
    Image.new("RGB", (15, 10)).save(data, "PNG")
    first = response(status)
    get = Mock(side_effect=[first, response(200, data.getvalue())])
    monkeypatch.setattr(downloader.requests, "get", get)
    delay = Mock()
    monkeypatch.setattr(downloader.time, "sleep", delay)
    assert downloader.download_image(URL)[0] == data.getvalue()
    assert [call.args[0] for call in get.call_args_list] == [URL, URL]
    first.close.assert_called_once()
    delay.assert_called_once_with(2)


@pytest.mark.parametrize("url,status,count", [
    (URL, 503, 2), (URL, 403, 1), (URL, 404, 1), (URL, 429, 1),
    ("https://example.org/photo.png", 503, 1), (URL + ".jpg", 503, 1),
])
def test_fallback_is_bounded(monkeypatch, url, status, count):
    get = Mock(return_value=response(status))
    monkeypatch.setattr(downloader.requests, "get", get)
    monkeypatch.setattr(downloader.time, "sleep", Mock())
    assert downloader.download_image(url) is None
    assert get.call_count == count
