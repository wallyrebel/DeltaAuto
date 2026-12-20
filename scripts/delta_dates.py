"""Verify the dates and original links on the two Cleveland Christmas notices."""
from bs4 import BeautifulSoup
import requests

SITE = "https://mississippideltareport.com"
CALENDAR = "https://www.msmainstreet.com/calendar/details/dec_19_twas_the_saturday_night_before_christmas_in_downtown_cleveland_christmas_drone_show"
RECORDS = {
    20861: {
        "link": "https://mississippideltareport.com/news/cleveland-main-street-announces-street-closure-for-event/19/12/2026/",
        "source": "https://www.facebook.com/885272857232373/posts/1171745695251753",
        "photo": 20860,
        "title": "Cleveland Main Street’s South Court notice was for the Dec. 19 drone show",
        "excerpt": "Cleveland Main Street issued its notice Friday evening for the Saturday, Dec. 19, Christmas program on South Court Street.",
        "paragraphs": [
            "Cleveland Main Street’s street closure notice applied to the downtown Christmas program scheduled for Saturday, Dec. 19, 2026.",
            "The Friday evening announcement asked visitors to bring lawn chairs. Its map marked a section of South Court Street for seating and showed barriers to vehicle traffic near the stage and South Bayou Avenue.",
            "The program called for music at 5 p.m. and the Lights Over Cleveland drone show at 6 p.m., according to the event listing from Mississippi Main Street. The map directed visitors to face the stage for the music and turn toward the Greenstrip for the drone show.",
            "Correction, Dec. 20, 2026. The original brief repeated the word “tomorrow” from Friday’s announcement after the scheduled event time had passed. The notice referred to Saturday, Dec. 19."
        ],
    },
    20865: {
        "link": "https://mississippideltareport.com/news/cleveland-announces-road-closures-for-event/20/12/2026/",
        "source": "https://www.facebook.com/895238399931462/posts/1196220269833272",
        "photo": 20864,
        "title": "Cleveland police traffic notice covered the Dec. 19 Christmas drone show",
        "excerpt": "The Cleveland Police Department issued its traffic notice on Dec. 18 for the drone show scheduled for Dec. 19.",
        "paragraphs": [
            "The Cleveland Police Department’s warning about downtown traffic restrictions concerned the Lights Over Cleveland drone show scheduled for 6 p.m. Saturday, Dec. 19, 2026.",
            "In a notice issued Friday evening, Police Chief Dudley Tribble asked motorists to allow extra travel time and drive with caution near the event.",
            "A map shared with the notice marked a restricted area near the post office where spectators were to be kept out from 5:45 to 6:15 p.m. Saturday. A separate map identified South Court Street as the recommended viewing area.",
            "Clarification, Dec. 20, 2026. The original brief left the event date unclear. The police notice referred to the night after the Friday announcement."
        ],
    },
}


def payload(item):
    links = (f'<em>Sources include <a href="{item["source"]}">the original notice and maps</a>'
             f' , <a href="{CALENDAR}">Mississippi Main Street</a> and <a href="https://www.50nightsoflights.com/">50 Nights of Lights</a>.</em>')
    body = "\n\n".join("<p>" + part + "</p>" for part in item["paragraphs"] + [links])
    return {"title": item["title"], "content": body, "excerpt": item["excerpt"]}


def api(number):
    return f"{SITE}/wp-json/wp/v2/posts/{number}"


def verify(number, item):
    response = requests.get(api(number), timeout=25)
    response.raise_for_status()
    post = response.json()
    assert post["id"] == number and post["status"] == "publish"
    assert post["link"] == item["link"] and post["featured_media"] == item["photo"]
    page = requests.get(item["link"], timeout=25)
    page.raise_for_status()
    assert page.url == item["link"]
    dom = BeautifulSoup(page.content, "html.parser")
    assert item["title"] in [h.get_text(" ", strip=True) for h in dom.select("h1,h2")]
    body = BeautifulSoup(post["content"]["rendered"], "html.parser")
    expected = BeautifulSoup(payload(item)["content"], "html.parser")
    assert list(body.stripped_strings) == list(expected.stripped_strings)
    visible = " ".join(dom.stripped_strings)
    assert all(t in visible for t in body.stripped_strings)
    for url in (item["source"], CALENDAR, "https://www.50nightsoflights.com/"):
        assert body.find("a", href=url) and dom.find("a", href=url)
    print("Verified original post, article and sources", number, item["link"], flush=True)


if __name__ == "__main__":
    for post_id, record in RECORDS.items():
        verify(post_id, record)

