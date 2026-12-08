"""Apply dated corrections to the thirteen verified December 6 bulletins on their existing permalinks."""
from datetime import datetime, timezone
from email.utils import format_datetime
from hashlib import sha256
import html
import json
import os
from pathlib import Path

import requests
from bs4 import BeautifulSoup

SITE = 'https://mississippideltareport.com'
MANIFEST = Path(__file__).with_name('dec6_bulletins.json')


def note(row):
    return (f'Archive correction, December 8, 2026. The National Weather Service in Jackson issued '
            f'this bulletin at {row["issued"]} on Sunday, December 6. It first appeared here on '
            f'December 8 without the original date. The text below describes the December 6 outlook.')


def read_post(session, url):
    response = session.get(url, params={'context': 'edit'}, timeout=20, allow_redirects=False)
    response.raise_for_status()
    return response.json()


def reconcile(session, row):
    url = SITE + '/wp-json/wp/v2/posts/' + str(row['id'])
    post = read_post(session, url)
    assert post['id'] == row['id'] and post['slug'] == row['slug'] and post['link'] == row['permalink']
    assert post['status'] == 'publish' and row['source_url'] in post['content']['raw']
    statement = note(row)
    prefix = f'<p><strong>{statement}</strong> <a href="https://www.weather.gov/jan/">Current NWS Jackson forecasts and alerts</a>.</p>'
    current = (post['title']['raw'], post['excerpt']['raw'], post['content']['raw'])
    if current[0] == row['title'] and current[1] == statement and current[2].startswith(prefix):
        return 'already corrected'
    assert post['modified_gmt'] == row['modified_gmt'] and post['title']['rendered'] == row['original_title'], 'Post has changed'
    for field in ('content','excerpt'):
        assert sha256(post[field]['rendered'].encode()).hexdigest() == row[field + '_hash'], 'Published text has changed'
    keep = {k: post[k] for k in ['slug','date_gmt','status','author','featured_media','categories','tags','link']}
    raw_body = prefix + '\n\n' + current[2]
    revision = datetime.fromisoformat(post['modified_gmt']).replace(tzinfo=timezone.utc)
    assert read_post(session, url)['modified_gmt'] == post['modified_gmt'], 'Concurrent edit'
    response = session.post(url, json=dict(title=row['title'], content=raw_body, excerpt=statement),
                            headers={'If-Unmodified-Since': format_datetime(revision, usegmt=True)},
                            timeout=25, allow_redirects=False)
    response.raise_for_status()
    saved = read_post(session, url)
    assert saved['title']['raw'] == row['title'] and saved['content']['raw'] == raw_body and saved['excerpt']['raw'] == statement
    assert all(saved[k] == v for k, v in keep.items())
    return 'corrected'


def main():
    assert os.environ['WORDPRESS_BASE_URL'].rstrip('/') == SITE
    rows = json.loads(MANIFEST.read_text(encoding='utf8'))
    results = []
    with requests.Session() as session:
        session.auth = (os.environ['WORDPRESS_USERNAME'], os.environ['WORDPRESS_APP_PASSWORD'])
        for row in rows:
            try:
                state = reconcile(session, row)
                page = requests.get(row['permalink'], timeout=25)
                page.raise_for_status()
                dom = BeautifulSoup(page.content, 'html.parser')
                assert any(h.get_text(' ', strip=True) == row['title'] for h in dom.select('h1,h2')) and note(row) in dom.get_text(' ', strip=True), 'Check public cache'
                results.append({'id':row['id'],'url':row['permalink'],'result':state})
            except Exception as exc:
                results.append({'id':row['id'],'url':row['permalink'],'hold':type(exc).__name__})
    Path('correction-receipt.json').write_text(json.dumps(results, indent=2))
    for r in results:
        print(r['id'], r.get('result', r.get('hold')))
    if any('hold' in r for r in results):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
