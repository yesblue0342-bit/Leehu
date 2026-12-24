import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from xml.etree import ElementTree as ET

from scripts import build_updates_index as updates
from scripts import build_literature as literature
from unittest.mock import patch


SM = "{http://www.sitemaps.org/schemas/sitemap/0.9}"


def seed_sitemap(root, entries=()):
    ET.register_namespace("", SM[1:-1])
    tree = ET.Element(SM + "urlset")
    for url, day in entries:
        node = ET.SubElement(tree, SM + "url")
        ET.SubElement(node, SM + "loc").text = url
        ET.SubElement(node, SM + "lastmod").text = day
    ET.ElementTree(tree).write(root / "sitemap.xml", encoding="utf-8", xml_declaration=True)


def sitemap_entries(root):
    return [(n.findtext(SM + "loc"), n.findtext(SM + "lastmod"))
            for n in ET.parse(root / "sitemap.xml").getroot()]


class UpdatesIndexTest(unittest.TestCase):
    def test_edit_changes_only_article_lastmod_and_keeps_publication_date(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            seed_sitemap(root)
            slug = "2026-08-26-space"
            page = root / "seo-updates" / slug / "index.html"
            page.parent.mkdir(parents=True)
            prefix = updates.ORIGIN + "/seo-updates/"
            url = prefix + slug + "/"
            page.write_text(
                f'<link rel="canonical" href="{url}"><h1>Space</h1>'
                '<script type="application/ld+json">{"@type":"Article",'
                '"datePublished":"2026-08-26","dateModified":"2026-12-24"}</script>',
                encoding="utf-8",
            )
            updates.build(root)
            expected = [(prefix, "2026-08-26"), (url, "2026-12-24")]
            self.assertEqual(sitemap_entries(root), expected)
            self.assertEqual(literature.additional_sitemap_urls(root), expected)
            self.assertEqual(updates.collect_updates(root)[0]["date"], "2026-08-26")

    def test_channel_link_points_to_the_novelist_and_preserves_other_search_links(self):
        from urllib.parse import parse_qs, urlsplit

        with tempfile.TemporaryDirectory() as directory:
            page = Path(directory) / "index.html"
            prefix = "<article>" + updates.LEGACY_SEARCH_LINK + '<div class="links">'
            suffix = "</div></article>"
            page.write_bytes((prefix + updates.LEGACY_SEARCH_LINK + suffix).encode())
            updates.fix_channel_link(page)
            result = page.read_bytes()
            self.assertEqual(result, (prefix + updates.PROFILE_LINK + suffix).encode())
            url = urlsplit(updates.NAVER_PROFILE)
            self.assertEqual(url.hostname, "m.search.naver.com")
            query = parse_qs(url.query)
            self.assertEqual(query["pkid"], ["1"])
            self.assertEqual(query["os"], ["215161"])
            self.assertEqual(query["query"], ["이후"])
            updates.fix_channel_link(page)
            self.assertEqual(page.read_bytes(), result)

    def test_index_uses_actual_heading_not_stale_ledger_labels(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            seed_sitemap(root)
            folder = root / 'seo-updates' / '2026-09-27-test'
            folder.mkdir(parents=True)
            url = updates.ORIGIN + '/seo-updates/2026-09-27-test/'
            (folder / 'index.html').write_text(
                f'<link rel="canonical" href="{url}"><h1>새로운 &amp; 실제 제목</h1>',
                encoding='utf-8',
            )
            (root / 'seo-updates' / 'index.html').write_text('잘못된 제목' * 5, encoding='utf-8')
            self.assertEqual(updates.build(root), 1)
            result = (root / 'seo-updates' / 'index.html').read_text(encoding='utf-8')
            self.assertEqual(result.count('<li>'), 1)
            self.assertIn('새로운 &amp; 실제 제목', result)
            self.assertNotIn('잘못된 제목', result)
            updates.build(root)
            self.assertEqual(result, (root / 'seo-updates' / 'index.html').read_text(encoding='utf-8'))

    def test_invalid_canonical_does_not_replace_existing_index(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            seed_sitemap(root)
            folder = root / 'seo-updates' / '2026-09-27-test'
            folder.mkdir(parents=True)
            (folder / 'index.html').write_text('<h1>제목</h1>', encoding='utf-8')
            target = root / 'seo-updates' / 'index.html'
            target.write_text('keep', encoding='utf-8')
            with self.assertRaises(ValueError):
                updates.build(root)
            self.assertEqual(target.read_text(encoding='utf-8'), 'keep')

    def test_duplicate_pointing_at_original_is_skipped_and_rss_carries_full_body(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            seed_sitemap(root)
            original = root / 'seo-updates' / '2026-09-27-orig'
            duplicate = root / 'seo-updates' / '2026-09-28-dup'
            original.mkdir(parents=True)
            duplicate.mkdir(parents=True)
            url = updates.ORIGIN + '/seo-updates/2026-09-27-orig/'
            (original / 'index.html').write_text(
                f'<html><head><link rel="canonical" href="{url}">'
                '<meta name="description" content="요약 문장">'
                '<script type="application/ld+json">{"@type": "Article", "datePublished": "2026-09-27T07:19:27"}</script>'
                '</head><body><article><h1>원본 제목</h1><p class="meta">소설가 이후 · 2026-09-27</p>'
                '<p>첫 문단입니다.</p><p>둘째 문단입니다.\n\n셋째 문단입니다.</p></article></body></html>',
                encoding='utf-8',
            )
            (duplicate / 'index.html').write_text(
                f'<link rel="canonical" href="{url}"><meta name="robots" content="noindex, follow"><h1>원본 제목</h1>',
                encoding='utf-8',
            )
            self.assertEqual(updates.build(root), 1)
            index = (root / 'seo-updates' / 'index.html').read_text(encoding='utf-8')
            self.assertEqual(index.count('<li>'), 1)
            self.assertNotIn('2026-09-28-dup', index)
            self.assertIn('href="' + updates.ORIGIN + '/seo-updates/rss.xml"', index)
            rss = ET.parse(root / 'seo-updates' / 'rss.xml')
            items = rss.findall('./channel/item')
            self.assertEqual([item.findtext('link') for item in items], [url])
            self.assertEqual(items[0].findtext('title'), '원본 제목')
            self.assertEqual(items[0].findtext('description'), '첫 문단입니다.\n\n둘째 문단입니다.\n\n셋째 문단입니다.')
            self.assertEqual(items[0].findtext('pubDate'), 'Sun, 27 Sep 2026 07:19:27 +0900')

    def test_publish_reconciles_stale_index_date_and_matches_full_sitemap(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            origin = updates.ORIGIN
            prefix = origin + "/seo-updates/"
            for path in ("index.html", "author/index.html",
                         "official-links/index.html", "works/index.html"):
                page = root / path
                page.parent.mkdir(parents=True, exist_ok=True)
                page.write_text('<script type="application/ld+json">'
                                '{"dateModified":"2026-09-08"}</script>', encoding="utf-8")
            notes = [{"slug": "note", "published_at": "2026-11-30T08:00:00+09:00"}]
            with patch.object(literature, "ROOT", root):
                literature.write_sitemap(notes)
                core = sitemap_entries(root)
                for slug, attrs in (
                    ("2026-12-01-old", ""),
                    ("2026-12-04-new", ""),
                    ("2026-12-05-duplicate", '<meta name="robots" content="noindex, follow">'),
                ):
                    page = root / "seo-updates" / slug / "index.html"
                    page.parent.mkdir(parents=True)
                    url = prefix + ("2026-12-01-old/" if attrs else slug + "/")
                    page.write_text(f'<link rel="canonical" href="{url}">{attrs}<h1>Title</h1>',
                                    encoding="utf-8")
                seed_sitemap(root, core + [(prefix, "2026-12-01"),
                    (prefix + "2026-12-01-old/", "2026-12-01"),
                    (prefix + "2026-12-04-new/", "2026-12-04"),
                    (prefix + "2026-12-05-duplicate/", "2026-12-05"),
                    (prefix + "2026-11-01-deleted/", "2026-11-01")])
                self.assertEqual(updates.build(root), 2)
                self.assertEqual(sitemap_entries(root), core + [
                    (prefix, "2026-12-04"),
                    (prefix + "2026-12-01-old/", "2026-12-01"),
                    (prefix + "2026-12-04-new/", "2026-12-04")])
                files = [root / name for name in
                         ("seo-updates/index.html", "seo-updates/rss.xml", "sitemap.xml")]
                snapshot = [file.read_bytes() for file in files]
                updates.build(root)
                self.assertEqual([file.read_bytes() for file in files], snapshot)
                literature.write_sitemap(notes)
                self.assertEqual((root / "sitemap.xml").read_bytes(), snapshot[-1])

    def test_missing_or_malformed_sitemap_does_not_replace_index_or_rss(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            page = root / "seo-updates/2026-12-04-new/index.html"
            page.parent.mkdir(parents=True)
            page.write_text(f'<link rel="canonical" href="{updates.ORIGIN}/seo-updates/2026-12-04-new/"><h1>Title</h1>', encoding="utf-8")
            index = root / "seo-updates/index.html"
            rss = root / "seo-updates/rss.xml"
            index.write_text("old index", encoding="utf-8")
            rss.write_text("old rss", encoding="utf-8")
            with self.assertRaises(FileNotFoundError):
                updates.build(root)
            (root / "sitemap.xml").write_text("bad xml", encoding="utf-8")
            with self.assertRaises(ET.ParseError):
                updates.build(root)
            self.assertEqual(index.read_text(encoding="utf-8"), "old index")
            self.assertEqual(rss.read_text(encoding="utf-8"), "old rss")

    def test_rss_is_capped_to_the_latest_items(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            seed_sitemap(root)
            for day in range(1, updates.RSS_ITEM_LIMIT + 3):
                stamp = (date(2026, 1, 1) + timedelta(days=day - 1)).isoformat()
                folder = root / 'seo-updates' / f'{stamp}-n{day}'
                folder.mkdir(parents=True)
                url = updates.ORIGIN + f'/seo-updates/{stamp}-n{day}/'
                (folder / 'index.html').write_text(f'<link rel="canonical" href="{url}"><h1>글 {day}</h1>', encoding='utf-8')
            self.assertEqual(updates.build(root), updates.RSS_ITEM_LIMIT + 2)
            items = ET.parse(root / 'seo-updates' / 'rss.xml').findall('./channel/item')
            self.assertEqual(len(items), updates.RSS_ITEM_LIMIT)
            self.assertEqual(items[0].findtext('title'), f'글 {updates.RSS_ITEM_LIMIT + 2}')
