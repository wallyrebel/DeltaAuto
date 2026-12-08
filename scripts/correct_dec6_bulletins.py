"""Read back the completed, dated corrections to the December 6 weather bulletins."""
import json
from pathlib import Path

import requests
from bs4 import BeautifulSoup

SITE = 'https://mississippideltareport.com'
MANIFEST = Path(__file__).with_name('dec6_bulletins.json')


def verify(row):
    response = requests.get(f"{SITE}/wp-json/wp/v2/posts/{row['id']}", timeout=25)
    response.raise_for_status()
    post = response.json()
    assert post['status'] == 'publish' and post['link'] == row['permalink'] and post['slug'] == row['slug']
    headline = BeautifulSoup(post['title']['rendered'], 'html.parser').get_text(' ', strip=True)
    assert headline == row['title']
    body = BeautifulSoup(post['content']['rendered'], 'html.parser')
    assert body.get_text(' ', strip=True).startswith('Archive correction, December 8, 2026.')
    assert row['issued'] + ' on Sunday, December 6.' in body.get_text(' ', strip=True)
    assert body.find('a', href=row['source_url'])
    page = requests.get(row['permalink'], timeout=25)
    page.raise_for_status()
    dom = BeautifulSoup(page.content, 'html.parser')
    assert any(h.get_text(' ', strip=True) == headline for h in dom.select('h1,h2'))
    visible = ' '.join(dom.stripped_strings)
    assert all(part in visible for part in body.stripped_strings)
    return {'id': row['id'], 'url': row['permalink'], 'verified': True}


def main():
    rows = json.loads(MANIFEST.read_text(encoding='utf8'))
    results = []
    for row in rows:
        try:
            results.append(verify(row))
        except Exception as exc:
            results.append({'id': row['id'], 'url': row['permalink'], 'hold': type(exc).__name__})
    Path('correction-receipt.json').write_text(json.dumps(results, indent=2))
    for result in results:
        print(result['id'], result.get('verified', result.get('hold')))
    if any('hold' in result for result in results):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
