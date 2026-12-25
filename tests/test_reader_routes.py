"""Check reader navigation without requesting Naver or sending shares."""
import json
import unittest
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, urlsplit


ROOT = Path(__file__).resolve().parents[1]
NOTES = {
    "연": "leehu-yeon-love-mutual-feeling",
    "데자뷔": "leehu-dejavu-writing-time-arrangement",
    "소나기": "leehu-sonagi-record-through-hardship",
}


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.links = []
        self.meta = {}
        self.feed((ROOT / path).read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "a":
            self.links.append(attrs.get("href", ""))
        elif tag == "meta":
            self.meta[attrs.get("property", attrs.get("name"))] = attrs.get("content")


class ReaderRoutes(unittest.TestCase):
    def test_profile_and_books_identify_the_novelist(self):
        for name in ("index.html", "author/index.html", "works/index.html", "official-links/index.html"):
            with self.subTest(name=name):
                page = Page(name)
                queries = [parse_qs(u.query) for u in map(urlsplit, page.links)
                           if u.hostname in ("m.search.naver.com", "search.naver.com")
                           and u.path == "/search.naver" and u.scheme == "https"]
                people = [q for q in queries if q.get("pkid") == ["1"] and q.get("os") == ["215161"]]
                self.assertTrue(any(q.get("query") == ["이후"] for q in people))
                books = [q for q in people if q.get("query") == ["이후 도서"]]
                self.assertEqual(len(books), 1)
                self.assertEqual(json.loads(books[0]["x_csa"][0])["workType"], "book")
                for channel in ("description", "og:description", "twitter:description"):
                    self.assertIn("소설가 이후", page.meta[channel])
                    for work in NOTES:
                        self.assertIn(f"《{work}》", page.meta[channel])

    def test_each_novel_has_a_readable_author_note(self):
        home, works = Page("index.html"), Page("works/index.html")
        for title, slug in NOTES.items():
            with self.subTest(title=title):
                href = f"/literature/{slug}/"
                self.assertIn(href, home.links)
                self.assertIn(href, works.links)
                article = Page(f"literature/{slug}/index.html")
                self.assertNotIn("noindex", article.meta.get("robots", "").lower())
                self.assertIn(title, article.meta["og:title"])
