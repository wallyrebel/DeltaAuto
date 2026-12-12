"""Verify Cleveland's December 11 postponement on its original public permalink."""
import requests
from bs4 import BeautifulSoup

SITE = "https://mississippideltareport.com"
API = SITE + "/wp-json/wp/v2/posts/20686"
LINK = SITE + "/news/event-postponed-because-of-weather/11/12/2026/"
NOTICE = "https://www.facebook.com/885272857232373/posts/1164058552687134"
CALENDAR = "https://www.50nightsoflights.com/"
TITLE = "Weather postpones Saturday’s Snow Party at the Cleveland Railroad Museum"
EXCERPT = "The museum's Snow Party had been scheduled for 1 to 5 p.m. Saturday, Dec. 12. Cleveland said it would announce a new date."
PARAGRAPHS = [
    'The Snow Party at the Cleveland Railroad Museum has been postponed because of the weather. The <a href="'+CALENDAR+'">50 Nights of Lights calendar</a> had listed the event for 1 to 5 p.m. Saturday, Dec. 12, in Cleveland.',
    'The <a href="'+NOTICE+'">City of Cleveland’s Friday notice</a> included the event flyer marked “Postponed due to weather.” The city said it would announce a new date. Its Dec. 11 notice did not give a replacement date or time.',
]


def verify_public():
    response = requests.get(API, timeout=25)
    response.raise_for_status()
    post = response.json()
    assert post["id"] == 20686 and post["status"] == "publish" and post["link"] == LINK
    assert post["featured_media"] == 20685
    assert BeautifulSoup(post["title"]["rendered"], "html.parser").get_text() == TITLE
    dom_response = requests.get(LINK, timeout=25)
    dom_response.raise_for_status()
    dom = BeautifulSoup(dom_response.content, "html.parser")
    assert any(h.get_text(" ", strip=True) == TITLE for h in dom.select("h1,h2"))
    article = BeautifulSoup(post["content"]["rendered"], "html.parser")
    actual = [p.get_text(" ", strip=True) for p in article.find_all("p")]
    expected = [BeautifulSoup(p, "html.parser").get_text(" ", strip=True) for p in PARAGRAPHS]
    assert expected == actual
    for source in (CALENDAR, NOTICE):
        assert article.find("a", href=source) and dom.find("a", href=source)
    visible = dom.get_text(" ", strip=True)
    assert all(t in visible for t in article.stripped_strings)
    print("Verified existing public post 20686, both sources and full article", LINK)


if __name__ == "__main__":
    verify_public()
