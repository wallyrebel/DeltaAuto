"""Keep the income comparison on post 20645 scoped to the four counties studied."""
from bs4 import BeautifulSoup
import requests

SITE = "https://mississippideltareport.com"
API = SITE + "/wp-json/wp/v2/posts/20645"
LINK = SITE + "/local-news/leflore-county-leads-delta-in-per-person-income-as-output-falls/10/12/2026/"
SOURCE = "https://fred.stlouisfed.org/series/PCPI28083"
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


if __name__ == "__main__":
    verify_public()
