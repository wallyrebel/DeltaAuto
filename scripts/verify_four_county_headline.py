"""Keep the income comparison on post 20645 scoped to the four counties studied."""
from datetime import datetime, timezone
from email.utils import format_datetime
from hashlib import sha256
import os

from bs4 import BeautifulSoup
import requests

SITE = "https://mississippideltareport.com"
API = SITE + "/wp-json/wp/v2/posts/20645"
LINK = SITE + "/local-news/leflore-county-leads-delta-in-per-person-income-as-output-falls/10/12/2026/"
SOURCE = "https://fred.stlouisfed.org/series/PCPI28083"
BEFORE = "Leflore County leads Delta in per-person income as output falls"
TITLE = "Leflore led four central Delta counties in per-person income as its economic output fell"


def verify_public():
    response = requests.get(API, timeout=20)
    response.raise_for_status()
    post = response.json()
    assert post["status"] == "publish" and post["link"] == LINK and post["featured_media"] == 20644
    assert post["title"]["rendered"] == TITLE
    page = requests.get(LINK, timeout=20)
    page.raise_for_status()
    dom = BeautifulSoup(page.content, "html.parser")
    assert any(node.get_text(" ", strip=True) == TITLE for node in dom.select("h1"))
    assert dom.find("a", href=SOURCE)
    body = BeautifulSoup(post["content"]["rendered"], "html.parser")
    assert all(text in dom.get_text(" ", strip=True) for text in body.stripped_strings)


def reconcile():
    assert os.environ["WORDPRESS_BASE_URL"].rstrip("/") == SITE
    with requests.Session() as session:
        session.auth = (os.environ["WORDPRESS_USERNAME"], os.environ["WORDPRESS_APP_PASSWORD"])
        response = session.get(API, params={"context": "edit"}, timeout=20, allow_redirects=False)
        assert response.status_code == 200
        before = response.json()
        assert before["id"] == 20645 and before["link"] == LINK and before["status"] == "publish"
        assert before["featured_media"] == 20644 and before["date_gmt"] == "2026-12-10T19:08:28"
        if before["title"]["raw"] != TITLE:
            assert before["title"]["raw"] == BEFORE and before["modified_gmt"] == before["date_gmt"]
            assert sha256(before["content"]["rendered"].encode()).hexdigest() == "323329a48cfdaa1f8480e1d3b8659794294fc44b56d3f40104e8f9a575f412df"
            revision = datetime.fromisoformat(before["modified_gmt"]).replace(tzinfo=timezone.utc)
            result = session.post(API, json={"title": TITLE}, headers={"If-Unmodified-Since": format_datetime(revision, usegmt=True)}, allow_redirects=False, timeout=20)
            assert result.status_code == 200
            after = result.json()
            assert after["title"]["raw"] == TITLE
            assert all(after[k] == before[k] for k in ("slug", "link", "status", "author", "date_gmt", "categories", "tags", "featured_media"))
            assert after["content"]["raw"] == before["content"]["raw"] and after["excerpt"]["raw"] == before["excerpt"]["raw"]
    verify_public()


if __name__ == "__main__":
    reconcile()
