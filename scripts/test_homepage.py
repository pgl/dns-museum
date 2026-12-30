"""Run with python3 -B -m unittest discover -s scripts."""

import re
import subprocess
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

import build


class HomepageTests(unittest.TestCase):
    def test_summary_counts_follow_published_exhibit_inventory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            content = root / "exhibits"
            content.mkdir()
            uploads = root / "uploads"
            public = build.ROOT / "public"

            def exhibit(slug, status="published", image=""):
                (content / f"{slug}.md").write_text(
                    f"---\ntitle: {slug}\nstatus: {status}\nimage: {image}\ncategory: Test\n---\nBody.\n",
                    encoding="utf-8",
                )

            def assert_totals(output, slugs):
                expected = len(slugs)
                home = (output / "index.html").read_text(encoding="utf-8")
                gallery = (output / "collection/index.html").read_text(encoding="utf-8")
                links = re.findall(r'href="/exhibits/([^"?#]+)', gallery)
                self.assertCountEqual(links, slugs)
                self.assertIn(f"View all {expected} exhibits", home)
                self.assertIn(f'class="gallery-count">{expected} exhibits</p>', gallery)

            exhibit("preview", image="https://example.test/preview.png")
            exhibit("plain")
            exhibit("upcoming", status="draft")
            output = root / "site"
            build.build(content, output, uploads, public / "static", public)
            assert_totals(output, ["preview", "plain"])

            home_before = (output / "index.html").read_bytes()
            exhibit("upcoming")
            with self.assertRaisesRegex(ValueError, "Editorial content differs"):
                build.refresh_home(content, output, uploads)
            self.assertEqual((output / "index.html").read_bytes(), home_before)
            assert_totals(output, ["preview", "plain"])

            rebuilt = root / "rebuilt"
            build.build(content, rebuilt, uploads, public / "static", public)
            assert_totals(rebuilt, ["preview", "plain", "upcoming"])

    def test_daily_cycle(self):
        entries = [
            dict(slug=str(i), image=str(i), title=str(i), category="Test", summary="")
            for i in range(54)
        ]
        images = {entry["image"]: "<img>" for entry in entries}
        entries.append(dict(slug="no-image", image="", title="", category="Test", summary=""))

        def selection(day):
            page = build.render_home(entries, images, utc_date=day)
            self.assertEqual(page.count("<img>"), 6)
            return re.findall(r'href="/exhibits/([^"]+)"', page)

        start = date(2026, 12, 31)
        days = [selection(start + timedelta(days=i)) for i in range(9)]
        self.assertEqual(days[0], selection(start))
        self.assertEqual(days[0], selection(start + timedelta(days=9)))
        self.assertCountEqual([slug for day in days for slug in day], images.keys())

    def test_refresh_only_replaces_homepage_and_preserves_it_on_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "site"
            command = [sys.executable, "-I", str(build.ROOT / "scripts/build.py"), "--output-dir", str(output)]
            subprocess.run(command, check=True, capture_output=True)
            index = output / "index.html"
            original = index.read_bytes()

            def files():
                return {p: p.stat().st_mtime_ns for p in output.rglob("*") if p.is_file() and p != index}

            before = files()
            index.write_text("previous day", encoding="utf-8")
            subprocess.run([*command, "--home-only"], check=True, capture_output=True)
            self.assertEqual(index.read_bytes(), original)
            self.assertEqual(files(), before)
            self.assertTrue(index.stat().st_mode & 0o004)
            index.write_text("last working homepage", encoding="utf-8")
            (output / "static/js/museum.js").rename(output / "unavailable.js")
            failure = subprocess.run([*command, "--home-only"], capture_output=True)
            self.assertNotEqual(failure.returncode, 0)
            self.assertIn(b"museum.js", failure.stderr)
            self.assertEqual(index.read_text(encoding="utf-8"), "last working homepage")


if __name__ == "__main__":
    unittest.main()
