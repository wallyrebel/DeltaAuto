"""Reconcile the December 8 Cleveland closure on the existing December 9 permalink."""
from datetime import datetime, timezone
from email.utils import format_datetime
from hashlib import sha256
import os
from xml.etree import ElementTree

import requests
from bs4 import BeautifulSoup

SITE = "https://mississippideltareport.com"
API = SITE + "/wp-json/wp/v2/posts/20622"
LINK = SITE + "/news/intersection-in-cleveland-to-close-for-the-day/09/12/2026/"
UPDATE = SITE + "/news/intersection-in-cleveland-mississippi-reopens-to-traffic/09/12/2026/"
FEED = "https://fetchrss.com/feed/1vcaujD2G3c21vhTtJ3ZGC3e.rss"
SOURCE = "https://www.facebook.com/885272857232373/posts/"
CLOSED = SOURCE + "1160265336399789"
OPEN = SOURCE + "1160580656368257"
TITLE = "Dec. 8 closure at North Bolivar and South Court in Cleveland ended that afternoon"
EXCERPT = "Cleveland announced the closure on the morning of Dec. 8 and reported at 2:21 p.m. that the intersection had reopened to all traffic."
NOTE = ("Correction, Dec. 9, 2026. " + EXCERPT +
        " The original closure notice below appeared here the following morning, after the intersection had reopened.")
PREFIX = f'<p><strong>{NOTE}</strong> <a href="{UPDATE}">Read the reopening notice</a>. <a href="{OPEN}">City of Cleveland update</a>.</p>'


def verify_public():
    public = requests.get(API, timeout=25)
    public.raise_for_status()
    post = public.json()
    assert post["status"] == "publish" and post["link"] == LINK
    assert post["title"]["rendered"] == TITLE
    body = BeautifulSoup(post["content"]["rendered"], "html.parser")
    assert NOTE in body.get_text(" ", strip=True) and all(body.find("a", href=u) for u in [CLOSED, OPEN, UPDATE])
    page = requests.get(LINK, timeout=25)
    page.raise_for_status()
    dom = BeautifulSoup(page.content, "html.parser")
    assert any(tag.get_text(" ", strip=True) == TITLE for tag in dom.select("h1,h2"))
    assert all(t in dom.get_text(" ", strip=True) for t in body.stripped_strings)


def correct():
    assert os.environ["WORDPRESS_BASE_URL"].rstrip("/") == SITE
    feed = requests.get(FEED, timeout=25)
    feed.raise_for_status()
    items = {item.findtext("link"): item for item in ElementTree.fromstring(feed.content).findall("./channel/item")}
    assert items[CLOSED].findtext("pubDate") == "Tue, 08 Dec 2026 14:17:18 +0000"
    assert items[OPEN].findtext("pubDate") == "Tue, 08 Dec 2026 20:21:53 +0000"
    assert "North Bolivar Avenue and South Court Street has reopened to all traffic" in items[OPEN].findtext("description")
    assert "will be closed beginning today, Tuesday, December 8, 2026" in items[CLOSED].findtext("description")
    with requests.Session() as session:
        session.auth = (os.environ["WORDPRESS_USERNAME"], os.environ["WORDPRESS_APP_PASSWORD"])
        def read():
            response = session.get(API, params={"context":"edit"}, allow_redirects=False, timeout=25)
            assert response.status_code == 200
            return response.json()
        before = read()
        assert before["id"] == 20622 and before["link"] == LINK and before["status"] == "publish"
        if before["title"]["raw"] == TITLE and before["content"]["raw"].startswith(PREFIX):
            verify_public()
            return
        assert before["modified_gmt"] == "2026-12-09T15:22:15" and before["title"]["raw"] == "Intersection in Cleveland to close for the day"
        assert sha256(before["content"]["rendered"].encode()).hexdigest() == "092ac466278633f503b88ab3b8e233d946027cdd14895f7454eb7f6cbc7a028e"
        assert sha256(before["excerpt"]["rendered"].encode()).hexdigest() == "44dc4739d4af6dce3901714962b2538ebd8d46b1fb44942f982134cca44066af"
        body = PREFIX + "\n\n" + before["content"]["raw"]
        assert read()["modified_gmt"] == before["modified_gmt"]
        revision = datetime.fromisoformat(before["modified_gmt"]).replace(tzinfo=timezone.utc)
        result = session.post(API, json={"title":TITLE,"excerpt":EXCERPT,"content":body},
                              headers={"If-Unmodified-Since":format_datetime(revision, usegmt=True)},
                              allow_redirects=False, timeout=25)
        assert result.status_code == 200
        after = read()
        assert after["content"]["raw"] == body and after["title"]["raw"] == TITLE and after["excerpt"]["raw"] == EXCERPT
        assert all(after[x] == before[x] for x in ("slug","date_gmt","author","status","link","categories","tags","featured_media"))
    verify_public()


if __name__ == "__main__":
    correct()
    print("Verified correction on original published post 20622")
