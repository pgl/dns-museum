"""RSS feed tests. Run with python3 -B -m unittest discover -s scripts."""

import json
import re
import shutil
import tempfile
import unittest
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from pathlib import Path

import build


class RssTests(unittest.TestCase):
    def test_published_inventory_matches_all_public_counts_and_links(self):
        public = build.ROOT / "public"
        content = build.ROOT / "content"
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "site"
            source = Path(directory) / "exhibits"
            shutil.copytree(content / "exhibits", source)
            for status in ("draft", "archived", "hidden", ""):
                (source / f"private-{status or 'missing'}.md").write_text(
                    f"---\ntitle: Private\ncategory: Private\n" + (f"status: {status}\n" if status else "") + "---\n",
                    encoding="utf-8",
                )
            # Start from published filenames, independently of the generated indexes.
            categories = {}
            for path in source.glob("*.md"):
                entry = build.parse_entry(path)
                if entry["status"] == "published":
                    categories.setdefault(build.category_url(entry["category"]), []).append(f"/exhibits/{path.stem}")
            expected = [url for group in categories.values() for url in group]
            canonical = ["https://dns.museum" + url for url in expected]
            build.build(source, output, content / "uploads", public / "static", public)

            def read(name):
                return (output / name).read_text(encoding="utf-8")

            def check_gallery(url, urls):
                gallery = read(url.lstrip("/") + "index.html")
                self.assertIn(f'class="gallery-count">{build.exhibit_count(len(urls))}</p>', gallery)
                self.assertCountEqual(re.findall(r'href="(/exhibits/[^"]+)"', gallery), urls)

            self.assertIn(f"View all {build.exhibit_count(len(expected))}", read("index.html"))
            check_gallery("/collection/", expected)
            cards = re.findall(r'class="category-card" href="([^"]+)".*?class="category-card-count">(\d+)',
                               read("categories/index.html"), re.S)
            self.assertCountEqual(cards, [(url, str(len(group))) for url, group in categories.items()])
            for url, group in categories.items():
                check_gallery(url, group)

            pages = ["/exhibits/" + p.parent.name for p in (output / "exhibits").glob("*/index.html")]
            self.assertCountEqual(pages, expected)
            for name in ("search-index.json", "museum-search.json"):
                records = json.loads(read(name))
                if name == "museum-search.json":
                    records = [item for item in records if item["url"].startswith("/exhibits/")]
                self.assertCountEqual([item["url"] for item in records], expected)
                self.assertTrue(all(item["url"] == "/exhibits/" + item["slug"] for item in records))

            feed = ET.parse(output / "rss.xml").getroot()
            self.assertEqual((feed.tag, feed.get("version")), ("rss", "2.0"))
            items = feed.findall("./channel/item")
            self.assertCountEqual([item.findtext("link") for item in items], canonical)
            self.assertCountEqual([item.findtext("guid") for item in items], canonical)
            sitemap = ET.parse(output / "sitemap.xml")
            locations = [loc.text for loc in sitemap.findall(".//{*}loc") if "/exhibits/" in loc.text]
            self.assertCountEqual(locations, canonical)
            dates = [parsedate_to_datetime(date.text) for date in feed.findall("./channel/item/pubDate")]
            self.assertEqual(dates, sorted(dates, reverse=True))
            for url in expected:
                self.assertIn('href="/rss.xml"', read(url.lstrip("/") + "/index.html"))

    def test_conflicting_urls_cannot_overwrite_a_page(self):
        public = build.ROOT / "public"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            metadata = "---\ntitle: Example\nstatus: published\nimage: https://example.test/preview.png\n"
            (root / "one.md").write_text(metadata + "category: Test\n---\n", encoding="utf-8")
            other = root / "two.md"
            other.write_text(metadata + "category: Test\nslug: one\n---\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "must match the filename"):
                build.published_entries(root)
            other.write_text(metadata + "category: Test!\n---\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Duplicate page URL /categories/test/"):
                build.build(root, root / "site", root / "uploads", public / "static", public)

    def test_feed_escapes_content_orders_dates_and_keeps_stable_urls(self):
        entries = [
            {"slug": "older", "title": "Older & wiser", "summary": "A <record> & its use.",
             "updated": "2024-01-02T03:04:05Z"},
            {"slug": "newer", "title": "Newer", "summary": 'Quote " & apostrophe \'',
             "updated": "2025-06-07T08:09:10+02:00"},
            {"slug": "undated", "title": "Undated", "summary": "No date", "updated": ""},
        ]
        feed = build.render_rss(entries)
        root = ET.fromstring(feed)
        items = root.findall("./channel/item")
        self.assertEqual([item.findtext("title") for item in items], ["Newer", "Older & wiser", "Undated"])
        self.assertEqual(items[0].findtext("pubDate"), "Sat, 07 Jun 2025 06:09:10 GMT")
        self.assertEqual(items[1].findtext("description"), "A <record> & its use.")
        self.assertIsNone(items[2].find("pubDate"))
        for item, slug in zip(items, ("newer", "older", "undated")):
            expected = f"https://dns.museum/exhibits/{slug}"
            self.assertEqual(item.findtext("link"), expected)
            self.assertEqual(item.findtext("guid"), expected)
            self.assertEqual(item.find("guid").attrib, {"isPermaLink": "true"})

    def test_only_published_entries_are_used_and_missing_dates_sort_last(self):
        with tempfile.TemporaryDirectory() as directory:
            content = Path(directory)
            (content / "published.md").write_text(
                "---\ntitle: Published\nsummary: Public\nstatus: published\nupdated: 2020-01-01\n---\nBody\n",
                encoding="utf-8",
            )
            (content / "draft.md").write_text(
                "---\ntitle: Draft\nsummary: Private\nstatus: draft\nupdated: 2026-01-01\n---\nBody\n",
                encoding="utf-8",
            )
            (content / "undated.md").write_text(
                "---\ntitle: Undated\nsummary: Public\nstatus: published\n---\nBody\n",
                encoding="utf-8",
            )
            root = ET.fromstring(build.render_rss(build.published_entries(content)))
        items = root.findall("./channel/item")
        self.assertEqual([item.findtext("title") for item in items], ["Published", "Undated"])
        self.assertNotIn("Draft", ET.tostring(root, encoding="unicode"))
        self.assertEqual(items[0].findtext("pubDate"), "Wed, 01 Jan 2020 00:00:00 GMT")
        self.assertIsNone(items[1].find("pubDate"))

    def test_common_layout_advertises_and_links_to_feed(self):
        page = build.layout("Test", "", "", Path("."), "/")
        self.assertIn('<link rel="alternate" type="application/rss+xml" title="DNS Museum exhibits" href="/rss.xml">', page)
        self.assertIn('<a href="/rss.xml">RSS</a>', page)


if __name__ == "__main__":
    unittest.main()
