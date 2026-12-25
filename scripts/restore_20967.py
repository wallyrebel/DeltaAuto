import datetime
import hashlib
import html
import os
from io import BytesIO
from urllib.parse import urlsplit

import requests
from bs4 import BeautifulSoup
from PIL import Image, ImageChops, ImageStat


from rss_to_wp.wordpress import WordPressClient

BASE = "https://mississippideltareport.com"
API = BASE + "/wp-json/wp/v2/"
POSTS = ((20967, 20966, 'api.weather.gov', '7a0cd77205bc4db1864f270431a4ec6a9b638413921b3400c3a9095da81793a4'),)
PIC = 'https://raw.githubusercontent.com/wallyrebel/MississippiNewsGroup/0f93e48474b70ce515009e9822756fe7ecab46c5/data/public-records/delta-showers-west-east-dec25-2026.png'
HASH = '4e9e643f12c8364fcda8a4c94c123513bb244835c74d6b0a72537fcbb9e50784'
ALT = 'Dec. 26 rain chances peak at 10 p.m. in Cleveland and Greenville and at 11 p.m. in Greenwood.'
META = {'id': 20967, 'link': 'https://mississippideltareport.com/local-news/saturday-rain-chances-peak-an-hour-later-in-greenwood-than-in-greenville-and-cleveland/25/12/2026/', 'slug': 'saturday-rain-chances-peak-an-hour-later-in-greenwood-than-in-greenville-and-cleveland', 'date_gmt': '2026-12-25T19:01:43', 'modified_gmt': '2026-12-25T19:01:43', 'author': 1, 'status': 'publish', 'tags': [70], 'categories': [67], 'title': {'rendered': 'Saturday rain chances peak an hour later in Greenwood than in Greenville and Cleveland'}, 'excerpt': {'rendered': '<p>The National Weather Service forecasts rain Saturday night in Greenville, Cleveland and Greenwood, with the highest hourly chances arriving at different times.</p>\n', 'protected': False}}
def read(endpoint, **params):
    response = requests.get(API + endpoint, params=params, timeout=25, allow_redirects=False)
    response.raise_for_status()
    return response.json()


def correct(client, post_id, old_media, source_host, digest):
    endpoint = f"posts/{post_id}"
    post = read(endpoint)
    body = post["content"]["rendered"]
    if post["status"] != "publish" or hashlib.sha256(body.encode()).hexdigest() != digest:
        raise ValueError(f"Post {post_id} needs editorial reconciliation")
    source, = [a["href"] for a in BeautifulSoup(body, "html.parser").select("a[href]")
               if urlsplit(a["href"]).hostname == source_host]
    title = html.unescape(post["title"]["rendered"])
    if post_id != 20967 or any(post[t] != v for t,v in META.items()):
        raise RuntimeError("Post changed, inspect before any write")
    if datetime.datetime.now(datetime.timezone.utc).date().isoformat() != "2026-12-25":
        raise RuntimeError("Expired")
    def check_pending():
        for kind in ('autosaves', 'revisions'):
            result = client.session.get(API+endpoint+'/'+kind,params={'context':'edit','per_page':1},
                                        timeout=20, allow_redirects=False)
            if result.status_code != 200 or result.json() != []:
                raise RuntimeError("Pending revision or autosave")
    check_pending()
    data = requests.get(PIC,timeout=25,allow_redirects=False).content
    if hashlib.sha256(data).hexdigest() != HASH:
        raise RuntimeError("Missing or changed asset")
    name = PIC.rsplit('/',1)[-1]
    title = ALT
    slug = name.removesuffix(".png")
    matches = read("media", slug=slug)
    if len(matches) > 1:
        raise ValueError("Multiple matching attachments")
    media_id = matches[0]["id"] if matches else None
    if post["featured_media"] not in {old_media, media_id}:
        raise ValueError(f"Featured image changed on {post_id}")
    if not media_id:
        if read(endpoint)["modified_gmt"] != META["modified_gmt"]:
            raise RuntimeError("Changed before upload")
        media_id = client.upload_media(data, name, title)
        if not media_id:
            raise RuntimeError("Reconcile the upload before retrying")
    media = read(f"media/{media_id}")
    if media["alt_text"] != title or media["slug"] != slug:
        raise ValueError("Unexpected attachment identity")
    url = media["source_url"]
    if urlsplit(url).hostname != urlsplit(BASE).hostname:
        raise ValueError("Unexpected media host")
    response = requests.get(url, timeout=25, allow_redirects=False)
    response.raise_for_status()
    actual = Image.open(BytesIO(response.content)).convert("RGB")
    expected = Image.open(BytesIO(data)).convert("RGB")
    if actual.size != expected.size or max(ImageStat.Stat(ImageChops.difference(actual, expected)).rms) > 8:
        raise ValueError("The published attachment differs from the intended graphic")
    if post["featured_media"] == old_media:
        latest = read(endpoint)
        if any(latest[k] != post[k] for k in ("modified_gmt", "content", "title", "featured_media", "status")):
            raise RuntimeError("Post changed after inspection")
        check_pending()
        saved = client.session.post(API + endpoint, json={"featured_media": media_id},
                                    timeout=25, allow_redirects=False)
        saved.raise_for_status()
    after = read(endpoint)
    if after["featured_media"] != media_id or any(
        post[k] != after[k] for k in ("link", "slug", "date_gmt", "status", "content", "title", "excerpt", "author", "categories", "tags")
    ):
        raise RuntimeError("Reconcile post before any additional write")
    print(f"Verified post {post_id} with attachment {media_id}")


if __name__ == "__main__":
    if os.environ.get("GITHUB_RUN_ATTEMPT") != "1":
        raise RuntimeError("Reconcile first")
    if os.environ["WORDPRESS_BASE_URL"].rstrip("/") != BASE:
        raise ValueError("Unexpected WordPress destination")
    client = WordPressClient(BASE, os.environ["WORDPRESS_USERNAME"], os.environ["WORDPRESS_APP_PASSWORD"])
    for record in POSTS:
        correct(client, *record)
