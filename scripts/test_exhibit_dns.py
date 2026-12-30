"""Run with python3 -B -m unittest discover -s scripts."""

import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import build
import check_exhibit_dns


SERVERS = ("ns1.domainintelligence.uk", "ns2.domainintelligence.uk")
SLUG = "example-exhibit"
SUMMARY = 'A "quoted" café exhibit summary'
SOA = "exhibit.dns.museum. 3600 IN SOA ns1.domainintelligence.uk. hostmaster.domainintelligence.uk. 2026123001 3600 900 1209600 3600"
WILDCARD = "*.exhibit.dns.museum. 3600 IN A 192.0.2.10"
TXT = 'example-exhibit.exhibit.dns.museum. 3600 IN TXT "A \\"quoted\\" caf\\195\\169" " exhibit summary"'
URI = 'example-exhibit.exhibit.dns.museum. 3600 IN URI 10 1 "https://dns.museum/exhibits/example-exhibit"'
ADDRESS = "example-exhibit.exhibit.dns.museum. 3600 IN A 192.0.2.10"


def transfer_output(*records, complete=True, include_wildcard=True):
    lines = [SOA, "exhibit.dns.museum. 3600 IN NS ns1.domainintelligence.uk.",
             "_acme-challenge.exhibit.dns.museum. 3600 IN NS ns2.domainintelligence.uk."]
    if include_wildcard:
        lines.append(WILDCARD)
    lines.extend(records)
    if complete:
        lines.append(SOA)
    return "\n".join(lines) + "\n"


class ExhibitDNSTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.site = Path(self.temporary.name)
        (self.site / "exhibits" / SLUG).mkdir(parents=True)
        (self.site / "search-index.json").write_text(json.dumps([
            {"slug": SLUG, "url": f"/exhibits/{SLUG}", "summary": SUMMARY}
        ]), encoding="utf-8")
        (self.site / "exhibits" / SLUG / "index.html").write_text(SUMMARY, encoding="utf-8")

    def run_check(self, primary=None, secondary=None):
        replies = [primary or transfer_output(ADDRESS, TXT, URI),
                   secondary or transfer_output(ADDRESS, TXT, URI)]
        with patch("check_exhibit_dns.transfer", side_effect=replies), redirect_stdout(io.StringIO()):
            return check_exhibit_dns.check_site(self.site)

    def test_matching_transfers_accept_escaped_utf8_and_multistring_txt(self):
        self.run_check()

    def test_servers_must_agree_on_wildcard_even_if_each_address_matches_locally(self):
        wrong = transfer_output(ADDRESS, TXT, URI).replace("192.0.2.10", "192.0.2.11")
        with self.assertRaisesRegex(ValueError, "wildcard"):
            self.run_check(secondary=wrong)

    def test_duplicate_txt_and_missing_exhibit_page_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "multiple TXT"):
            self.run_check(secondary=transfer_output(ADDRESS, TXT, TXT, URI))
        (self.site / "exhibits" / SLUG / "index.html").unlink()
        with self.assertRaisesRegex(ValueError, "search-index.json"):
            self.run_check()

    def test_missing_txt_reports_slug_and_type(self):
        output = transfer_output(ADDRESS, URI)
        with self.assertRaisesRegex(ValueError, SLUG) as error:
            self.run_check(output, output)
        self.assertIn("TXT", str(error.exception))

    def test_extra_record_reports_extra_slug(self):
        extra = "unknown-exhibit.exhibit.dns.museum. 3600 IN TXT \"extra\""
        output = transfer_output(ADDRESS, TXT, URI, extra)
        with self.assertRaisesRegex(ValueError, "unknown-exhibit"):
            self.run_check(output, output)

    def test_wrong_secondary_data_reports_server_and_slug(self):
        wrong = transfer_output("example-exhibit.exhibit.dns.museum. 3600 IN A 192.0.2.99", TXT, URI)
        with self.assertRaisesRegex(ValueError, SERVERS[1]) as error:
            self.run_check(transfer_output(ADDRESS, TXT, URI), wrong)
        self.assertIn(SLUG, str(error.exception))

    def test_wrong_txt_and_uri_report_server_slug_and_type(self):
        cases = (
            ("TXT", 'example-exhibit.exhibit.dns.museum. 3600 IN TXT "wrong summary"'),
            ("URI", 'example-exhibit.exhibit.dns.museum. 3600 IN URI 10 1 "https://example.test/wrong"'),
        )
        for kind, wrong_record in cases:
            with self.subTest(kind=kind):
                records = [ADDRESS, TXT, URI]
                records[1 if kind == "TXT" else 2] = wrong_record
                with self.assertRaisesRegex(ValueError, SERVERS[1]) as error:
                    self.run_check(transfer_output(ADDRESS, TXT, URI), transfer_output(*records))
                self.assertIn(SLUG, str(error.exception))
                self.assertIn(kind, str(error.exception))

    def test_missing_wildcard_reports_wildcard_and_a(self):
        output = transfer_output(ADDRESS, TXT, URI, include_wildcard=False)
        with self.assertRaisesRegex(ValueError, "A") as error:
            self.run_check(output, output)
        self.assertIn("*", str(error.exception))

    def test_incomplete_transfer_reports_server(self):
        output = transfer_output(ADDRESS, TXT, URI, complete=False)
        with self.assertRaisesRegex(ValueError, SERVERS[1]):
            self.run_check(transfer_output(ADDRESS, TXT, URI), output)

    def test_failed_transfer_reports_server(self):
        timeout = subprocess.TimeoutExpired("dig", 5)
        with patch("check_exhibit_dns.transfer", side_effect=[timeout, transfer_output(ADDRESS, TXT, URI)]), redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(ValueError, SERVERS[0]):
                check_exhibit_dns.check_site(self.site)


class DeploymentTests(unittest.TestCase):
    def test_failed_dns_check_prevents_release_with_or_without_explicit_flag(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "release"
            for flags in ([], ["--check-dns"]):
                production = build.ROOT / "content/exhibits" if not flags else build.PRODUCTION_EXHIBITS
                args = ["build.py", "--output-dir", str(output), *flags]
                with self.subTest(flags=flags), patch.object(build, "PRODUCTION_EXHIBITS", production), \
                        patch.object(sys, "argv", args), patch("build.subprocess.run") as check, \
                        redirect_stderr(io.StringIO()) as errors:
                    check.return_value.returncode = 1
                    self.assertEqual(build.main(), 1)
                    check.assert_called_once()
                    self.assertIn("DNS verification failed", errors.getvalue())
                    self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
