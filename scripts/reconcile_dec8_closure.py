"""Verify the public correction on the original December 8 Cleveland closure notice."""
import requests
from bs4 import BeautifulSoup

SITE = "https://mississippideltareport.com"
API = SITE + "/wp-json/wp/v2/posts/20622"
LINK = SITE + "/news/intersection-in-cleveland-to-close-for-the-day/09/12/2026/"
UPDATE = SITE + "/news/intersection-in-cleveland-mississippi-reopens-to-traffic/09/12/2026/"
SOURCE = "https://www.facebook.com/885272857232373/posts/"
CLOSED = SOURCE + "1160265336399789"
OPEN = SOURCE + "1160580656368257"
TITLE = "Dec. 8 closure at North Bolivar and South Court in Cleveland ended that afternoon"
EXCERPT = "Cleveland announced the closure on the morning of Dec. 8 and reported at 2:21 p.m. that the intersection had reopened to all traffic."
NOTE = ("Correction, Dec. 9, 2026. " + EXCERPT +
        " The original closure notice below appeared here the following morning, after the intersection had reopened.")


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


if __name__ == "__main__":
    verify_public()
    print("Verified existing correction on post 20622")
