"""Replace the two verified stock attachments on the December 1 awards reports."""

import hashlib
import html
import os
from io import BytesIO
from urllib.parse import urlsplit

import requests
from bs4 import BeautifulSoup
from PIL import Image, ImageChops, ImageStat

from rss_to_wp.images.college import college_graphic
from rss_to_wp.wordpress import WordPressClient

BASE = "https://mississippideltareport.com"
API = BASE + "/wp-json/wp/v2/"
POSTS = (
    (20355, 20354, "gostatesmen.com", "813016ca7b55931bff203722a0811aec07bc1398f72af93c7bfb7dd9eb7dcecf"),
    (20357, 20356, "mvsusports.com", "f8f229e65404722d51b5b7606885200850ff49f38fb7633a45ed79cade7a86c5"),
)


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
    data, name, _ = college_graphic(source, title)
    slug = name.removesuffix(".png")
    matches = read("media", slug=slug)
    if len(matches) > 1:
        raise ValueError("Multiple matching attachments")
    media_id = matches[0]["id"] if matches else None
    if post["featured_media"] not in {old_media, media_id}:
        raise ValueError(f"Featured image changed on {post_id}")
    if not media_id:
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
        saved = client.session.post(API + endpoint, json={"featured_media": media_id},
                                    timeout=25, allow_redirects=False)
        saved.raise_for_status()
    after = read(endpoint)
    if after["featured_media"] != media_id or any(
        post[k] != after[k] for k in ("link", "slug", "status", "content", "title", "excerpt", "author", "categories", "tags")
    ):
        raise RuntimeError("Reconcile post before any additional write")
    print(f"Verified post {post_id} with attachment {media_id}")


if __name__ == "__main__":
    if os.environ["WORDPRESS_BASE_URL"].rstrip("/") != BASE:
        raise ValueError("Unexpected WordPress destination")
    client = WordPressClient(BASE, os.environ["WORDPRESS_USERNAME"], os.environ["WORDPRESS_APP_PASSWORD"])
    for record in POSTS:
        correct(client, *record)
