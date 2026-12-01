"""Guard ProfilePage DateTime, verified releases, and sitemap consistency."""
import re
import unittest
from datetime import datetime, timedelta, timezone
from xml.etree import ElementTree as ET
from tests.test_author_identity import ROOT, ORIGIN, graphs
from scripts.build_literature import core_page_lastmod

class ProfileReleaseTests(unittest.TestCase):
    def test_profile_and_core_pages_use_timezone_aware_datetime(self):
        ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        sitemap = {n.findtext("s:loc", namespaces=ns): n.findtext("s:lastmod", namespaces=ns)
                   for n in ET.parse(ROOT / "sitemap.xml").getroot()}
        for page, path in [("index.html", "/"), ("author/index.html", "/author/"), ("official-links/index.html", "/official-links/")]:
            with self.subTest(page=page):
                node = next(n for n in graphs(page) if n.get("url") == ORIGIN + path and "dateModified" in n)
                value = node["dateModified"]
                self.assertRegex(value, r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:Z|[+-]\d{2}:\d{2})$")
                dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
                self.assertIsNotNone(dt.utcoffset())
                self.assertLessEqual(dt, datetime.now(timezone.utc))
                self.assertEqual(core_page_lastmod(page), dt.date().isoformat())
                self.assertGreaterEqual(sitemap[ORIGIN + path], dt.date().isoformat())
                if path != "/":
                    self.assertEqual(sitemap[ORIGIN + path], dt.date().isoformat())

    def test_release_facts_match_visible_links_and_artist(self):
        sources = [("shinnanda", "\uc2e0\ub09c\ub2e4", "2026-11-30", "https://vibe.naver.com/album/39357892", "https://www.youtube.com/watch?v=KHMU16HNMyc"),
                   ("cloud-pocket", "\uad6c\ub984 \uc8fc\uba38\ub2c8", "2026-12-01", "https://vibe.naver.com/album/39366127", "https://www.youtube.com/watch?v=-O2ZChc9HUY")]
        nodes = graphs("official-links/index.html")
        for anchor, title, released, album, video in sources:
            node = next(n for n in nodes if n.get("@id") == ORIGIN + "/official-links/#" + anchor)
            self.assertEqual(node["@type"], "MusicRecording")
            self.assertEqual(node["name"], title)
            self.assertEqual(node["datePublished"], released)
            self.assertEqual(node["byArtist"]["@id"], ORIGIN + "/#person")
            self.assertIn(album, node["citation"])
            self.assertIn(video, node["citation"])
            for page in ("index.html", "author/index.html", "official-links/index.html"):
                body = (ROOT / page).read_text(encoding="utf-8").split("</head>")[-1]
                self.assertIn(title, body)
                self.assertIn(album, body)
                self.assertIn(video, body)
                self.assertNotIn("2026.11.30 \ubc1c\ub9e4 \uc608\uc815", body)
        home = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn('\uacf5\uc2dd YouTube \uc74c\uc6d0', home)
        self.assertNotRegex(home, r'href="[^"]*-O2ZChc9HUY"[^>]*>[^<]*\ubba4\uc9c1\ube44\ub514\uc624')
