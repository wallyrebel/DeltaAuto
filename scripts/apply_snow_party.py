"""Apply the reviewed revision to the exact, untouched Dec. 11 brief."""
from datetime import datetime, timezone
from email.utils import format_datetime
import hashlib
import os
from xml.etree import ElementTree

import requests
from bs4 import BeautifulSoup
from verify_snow_party import API, CALENDAR, EXCERPT, LINK, NOTICE, PARAGRAPHS, SITE, TITLE, verify_public


def apply():
    city = requests.get("https://fetchrss.com/feed/1vcaujD2G3c21vhTtJ3ZGC3e.rss", timeout=20)
    city.raise_for_status()
    item, = [it for it in ElementTree.fromstring(city.content).findall("channel/item") if it.findtext("link") == NOTICE]
    assert item.findtext("pubDate") == "Fri, 11 Dec 2026 17:58:15 +0000"
    assert "postpone due to weather" in (item.findtext("description") or "").casefold()
    calendar = requests.get(CALENDAR, timeout=20)
    calendar.raise_for_status()
    listing = " ".join(BeautifulSoup(calendar.content, "html.parser").stripped_strings)
    assert "December 12 from 1:00–5:00 PM Cleveland Railroad Museum: Snow Party" in listing
    assert os.environ["WORDPRESS_BASE_URL"].rstrip("/") == SITE
    with requests.Session() as session:
        session.auth = (os.environ["WORDPRESS_USERNAME"], os.environ["WORDPRESS_APP_PASSWORD"])
        def read():
            response = session.get(API, params={"context": "edit"}, timeout=20, allow_redirects=False)
            assert response.status_code == 200
            return response.json()
        before = read()
        assert before["id"] == 20686 and before["status"] == "publish" and before["link"] == LINK
        if before["title"]["raw"] == TITLE:
            return verify_public()
        assert before["modified_gmt"] == before["date_gmt"] == "2026-12-12T00:48:31"
        assert before["featured_media"] == 20685 and before["title"]["raw"] == "Event postponed because of weather"
        for field, digest in {
            "content": "c59351e3a36731a6c9aa2fc9f4f789c6e927458cf5063e942a40cba2cafb7bbc",
            "excerpt": "fa2988ced74f3282f8fe6ab9447a76f68d672a8729c887000dbd06cbddba2177",
        }.items():
            assert hashlib.sha256(before[field]["rendered"].encode()).hexdigest() == digest
        assert read()["modified_gmt"] == before["modified_gmt"]
        revision = datetime.fromisoformat(before["modified_gmt"]).replace(tzinfo=timezone.utc)
        body = "\n\n".join("<p>"+p+"</p>" for p in PARAGRAPHS)
        result = session.post(API, json={"title":TITLE,"content":body,"excerpt":EXCERPT},
                              headers={"If-Unmodified-Since":format_datetime(revision,usegmt=True)},
                              allow_redirects=False,timeout=20)
        assert result.status_code == 200
        after = read()
        assert all(before[k] == after[k] for k in ("slug","link","author","status","categories","tags","date_gmt","featured_media"))
        assert after["content"]["raw"] == body and after["excerpt"]["raw"] == EXCERPT
    verify_public()


if __name__ == "__main__":
    apply()
