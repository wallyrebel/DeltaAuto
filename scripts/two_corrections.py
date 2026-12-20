from datetime import datetime, timezone
from email.utils import format_datetime
from hashlib import sha256
from xml.etree import ElementTree
import os

from delta_dates import SITE, RECORDS, api, payload, verify, requests, BeautifulSoup

ORIGINALS = {20861: {'date': 'Sat, 19 Dec 2026 02:35:42 +0000',
         'digest': 'f322363636ce33809b3746b44e6dface81bda44c76c9470c4677f39d763bd4eb',
         'feed': 'https://fetchrss.com/feed/1vcaujD2G3c21vhTtJ3ZGC3e.rss',
         'phrase': 'lawn chair',
         'published': '2026-12-20T03:33:33'},
 20865: {'date': 'Sat, 19 Dec 2026 01:59:08 +0000',
         'digest': '7e3b90de38ed2a1d8cff43db6029a7790d11a81c3dccc67bb6c4a6d47c769a7c',
         'feed': 'https://fetchrss.com/feed/1vcaujD2G3c21vhTu57ktBFq.rss',
         'phrase': 'Dudley Tribble',
         'published': '2026-12-20T16:36:30'}}
KEEP = ("slug", "link", "author", "status", "categories", "tags", "date_gmt", "featured_media")


def digest(post):
    return sha256("\n".join(post[k]["rendered"] for k in ("title","excerpt","content")).encode()).hexdigest()


def sources():
    # The desk verified the Main Street calendar. Recheck the producer's
    # listing with the full date and time, and both feeds, on the runner.
    res = requests.get("https://www.50nightsoflights.com/", timeout=20)
    res.raise_for_status()
    listing = " ".join(BeautifulSoup(res.content, "html.parser").stripped_strings)
    assert "Lights Over Cleveland" in listing and "Drone Show" in listing
    assert "December 19, 2026 at 6:00 PM" in listing
    for number, item in RECORDS.items():
        data = ORIGINALS[number]
        response = requests.get(data["feed"], timeout=25)
        response.raise_for_status()
        entry, = [v for v in ElementTree.fromstring(response.content).findall("channel/item")
                  if v.findtext("link") == item["source"]]
        assert entry.findtext("pubDate") == data["date"]
        description = entry.findtext("description") or ""
        assert data["phrase"] in description and "tomorrow" in description
        assert "970058868_1645963527561037_9024572749331024497_n.jpg" in description


def apply():
    sources()
    assert os.environ["WORDPRESS_BASE_URL"].rstrip("/") == SITE
    with requests.Session() as session:
        session.auth = (os.environ["WORDPRESS_USERNAME"], os.environ["WORDPRESS_APP_PASSWORD"])

        def read(number):
            r = session.get(api(number), params={"context":"edit"}, allow_redirects=False, timeout=20)
            assert r.status_code == 200
            return r.json()

        for number, item in RECORDS.items():
            before = read(number)
            assert before["id"] == number and before["status"] == "publish"
            assert before["link"] == item["link"] and before["featured_media"] == item["photo"]
            data = payload(item)
            if all(before[k]["raw"] == value for k, value in data.items()):
                continue
            assert before["modified_gmt"] == before["date_gmt"] == ORIGINALS[number]["published"]
            assert digest(before) == ORIGINALS[number]["digest"]
            revision = datetime.fromisoformat(before["modified_gmt"]).replace(tzinfo=timezone.utc)
            second = read(number)
            assert second["modified_gmt"] == before["modified_gmt"] and digest(second) == digest(before)
            r = session.post(api(number), json=data, allow_redirects=False, timeout=25,
                             headers={"If-Unmodified-Since":format_datetime(revision, usegmt=True)})
            assert r.status_code == 200
            updated = read(number)
            assert all(updated[k] == before[k] for k in KEEP)
            assert all(updated[k]["raw"] == value for k, value in data.items())
            print("Updated verified copy only", number, flush=True)
    for number, item in RECORDS.items():
        verify(number, item)


if __name__ == "__main__":
    apply()

