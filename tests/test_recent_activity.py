"""Keep recent credits visible even without client-side rendering."""
from html.parser import HTMLParser
import unittest

from tests.test_author_identity import ROOT, ORIGIN, graphs


class Introduction(HTMLParser):
    def __init__(self, page):
        super().__init__()
        self.inside = False
        self.text = []
        self.feed((ROOT / page).read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attrs):
        if tag == "header" and "hero" in dict(attrs).get("class", "").split():
            self.inside = True

    def handle_endtag(self, tag):
        if tag == "header":
            self.inside = False

    def handle_data(self, text):
        if self.inside:
            self.text.append(text)


class RecentActivityTest(unittest.TestCase):
    def test_guest_pages_name_the_same_artist_and_film_submission(self):
        for page in ("index.html", "author/index.html", "official-links/index.html"):
            with self.subTest(page=page):
                intro = "".join(Introduction(page).text)
                nodes = graphs(page)
                person = next(n for n in nodes if n["@id"] == ORIGIN + "/#person")
                self.assertIn("SAP 전문가", person["jobTitle"])
                self.assertIn("단편영화 감독", person["jobTitle"])
                for text in (intro, person["description"]):
                    for fact in ("그러나 결코 시들지 않는 꽃", "부산국제단편영화제",
                                 "AI 경쟁", "출품", "구름 주머니", "신난다", "SAP 전문가"):
                        self.assertIn(fact, text)

    def test_film_credit_points_to_the_author_and_is_a_submission(self):
        film = next(n for n in graphs("author/index.html") if n["@type"] == "Movie")
        self.assertEqual(film["director"]["@id"], ORIGIN + "/#person")
        self.assertEqual(film["name"], "그러나 결코 시들지 않는 꽃")
        self.assertIn("출품", film["description"])
        self.assertNotIn("award", film)
