"""Protect the two public landing pages reached from Naver search."""
import json
from html.parser import HTMLParser
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = 'https://xn--hu5b23z.com'


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.tags = {}
        self.source = (ROOT / path).read_text(encoding='utf-8')
        self.feed(self.source)

    def handle_starttag(self, tag, attrs):
        self.tags.setdefault(tag, []).append(dict(attrs))

    def attr(self, tag, name):
        return [t.get(name, '') for t in self.tags.get(tag, [])]


class SearchEntryTest(unittest.TestCase):
    def test_canonicals_and_headings(self):
        for path, suffix in [('index.html', '/'), ('author/index.html', '/author/')]:
            with self.subTest(path=path):
                page = Page(path)
                canonical = [l['href'] for l in page.tags['link'] if l.get('rel') == 'canonical']
                self.assertEqual(canonical, [ORIGIN + suffix])
                self.assertEqual(len(page.tags['h1']), 1)
                self.assertTrue(all('noindex' not in m.get('content', '').lower()
                                    for m in page.tags['meta'] if m.get('name') == 'robots'))
                self.assertIn('os=215161', page.source)

    def test_profile_routes_to_home_and_books(self):
        page = Page('author/index.html')
        nav = re.search(r'<nav class="profile-actions".*?</nav>', page.source, re.S).group()
        for link in ('href="/"', 'href="/works/"'):
            self.assertIn(link, nav)

    def test_home_snippet_and_channels(self):
        page = Page('index.html')
        meta = {m.get('property', m.get('name')): m.get('content') for m in page.tags['meta']}
        title = re.search(r'<title>(.*?)</title>', page.source).group(1)
        self.assertTrue(title.startswith('소설가 이후'))
        self.assertTrue(all(alt.strip() for alt in page.attr('img', 'alt')))
        for prefix in ('og', 'twitter'):
            self.assertEqual(meta[prefix + ':title'], title)
            self.assertEqual(meta[prefix + ':description'], meta['description'])
        nodes = [node for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>',
                                               page.source, re.S)
                 for node in json.loads(block).get('@graph', [])]
        person = next(n for n in nodes if n.get('@id') == ORIGIN + '/#person')
        for url in ('https://www.youtube.com/@Yesblue1234',
                    'https://www.youtube.com/channel/UCQdIJKAOKVI8pKIsvcFBEKA'):
            self.assertIn(url, page.attr('a', 'href'))
            self.assertIn(url, person['sameAs'])
        self.assertIn('favicon.ico', (ROOT / 'Dockerfile').read_text(encoding='utf-8'))
