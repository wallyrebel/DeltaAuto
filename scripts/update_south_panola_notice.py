"""Bounded correction of the November 28 pregame notice after the final was verified."""
import os

import requests


SITE = "https://mississippideltareport.com"
POST = SITE + "/wp-json/wp/v2/posts/20292"
OLD_TITLE = "SP Tigers to play Warren Central in North Half championship game"
NEW_TITLE = "South Panola–Warren Central pregame notice, updated with Friday’s final"
OLD_EXCERPT = "The SP Tigers are scheduled to travel to Vicksburg to face Warren Central in a state championship North Half game."
NEW_EXCERPT = "South Panola beat Warren Central 24–21 in Vicksburg on Nov. 27 and advanced to the Class 6A championship."
ORIGINAL = "The SP Tigers are scheduled to play Warren Central in a state championship North Half game in Vicksburg."
SOURCE = "https://www.facebook.com/1307924034704058/posts/1596494335847025"
RESULT = SITE + "/local-news/south-panola-rallies-past-warren-central-to-reach-class-6a-final/28/11/2026/"
NOTICE = ('<p><strong>Correction, Nov. 28.</strong> This pregame notice appeared here after Friday’s game had ended. '
          'South Panola beat Warren Central 24–21 in Vicksburg on Nov. 27. '
          f'<a href="{RESULT}">Read the game report and Class 6A championship schedule</a>.</p>'
          '\n<p><strong>Original pregame notice</strong></p>\n')
EXPECTED_HTML = (f'<p>{ORIGINAL}</p>\n<p><em>Source: <a href="{SOURCE}" target="_blank" '
                 'rel="noopener">Original Article</a></em></p>')


def get(url, **kwargs):
    res = requests.get(url, timeout=(8, 25), allow_redirects=False, **kwargs)
    assert res.status_code == 200, ("Read failed", res.status_code)
    return res


def main():
    assert os.environ["WORDPRESS_BASE_URL"].rstrip("/") == SITE
    auth = (os.environ["WORDPRESS_USERNAME"], os.environ["WORDPRESS_APP_PASSWORD"])
    final = get(SITE + "/wp-json/wp/v2/posts/20294").json()
    assert final["status"] == "publish" and final["link"] == RESULT
    assert "24-21" in final["content"]["rendered"].replace("–", "-")
    assert "South Panola" in get(RESULT).text
    post = get(POST, auth=auth, params={"context":"edit"}).json()
    assert post["id"] == 20292 and post["slug"] == "sp-tigers-to-play-warren-central-in-north-half-championship-game"
    assert post["status"] == "publish" and post["featured_media"] == 20291
    raw = post["content"]["raw"]
    if post["title"]["raw"] != NEW_TITLE or not raw.startswith(NOTICE):
        assert post["modified_gmt"] == post["date_gmt"] == "2026-11-28T21:33:46"
        assert post["title"]["raw"] == OLD_TITLE and post["excerpt"]["raw"].strip() == OLD_EXCERPT
        assert post["content"]["rendered"].strip() == EXPECTED_HTML
        before = {key: post[key] for key in ("status", "slug", "author", "categories", "tags", "featured_media", "date_gmt", "link")}
        res = requests.post(POST, auth=auth, json={"title":NEW_TITLE, "excerpt":NEW_EXCERPT, "content":NOTICE + raw},
                            timeout=(8, 35), allow_redirects=False)
        assert res.status_code == 200, ("Update failed", res.status_code)
        updated = get(POST, auth=auth, params={"context":"edit"}).json()
        assert all(updated[k] == v for k, v in before.items())
        assert updated["content"]["raw"] == NOTICE + raw and updated["title"]["raw"] == NEW_TITLE
        assert updated["excerpt"]["raw"] == NEW_EXCERPT
    public = get(POST).json()
    assert public["status"] == "publish" and public["link"] == post["link"]
    for html in [public["content"]["rendered"], get(public["link"]).text]:
        assert RESULT in html and ORIGINAL in html and SOURCE in html and "Correction, Nov. 28." in html
    print("Verified public correction", public["id"], public["link"])


if __name__ == "__main__":
    main()
