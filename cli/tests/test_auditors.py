import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEO_CLI = ROOT / "seo_audit.py"
DNS_CLI = ROOT / "email_dns_audit.py"
FIX = ROOT / "fixtures"


class TestAuditors(unittest.TestCase):
    def test_seo_audit_good_sample_scores_100(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            j_out = Path(tmp) / "seo.json"
            subprocess.run(
                [
                    sys.executable,
                    str(SEO_CLI),
                    "--html-file",
                    str(FIX / "sample-page.html"),
                    "--base-url",
                    "https://example.com/sample-page",
                    "--json-out",
                    str(j_out),
                ],
                check=True,
                capture_output=True,
                text=True,
            )
            data = json.loads(j_out.read_text(encoding="utf-8"))
            self.assertEqual(data["score"], 100)
            self.assertEqual(data["summary"]["fail"], 0)
            self.assertEqual(data["summary"]["hreflang_count"], 1)

    def test_seo_audit_catches_noindex_and_missing_meta(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.html"
            bad.write_text('<html><head><meta name="robots" content="noindex"></head><body></body></html>', encoding="utf-8")
            j_out = Path(tmp) / "bad.json"
            subprocess.run(
                [sys.executable, str(SEO_CLI), "--html-file", str(bad), "--json-out", str(j_out)],
                check=True,
                capture_output=True,
                text=True,
            )
            data = json.loads(j_out.read_text(encoding="utf-8"))
            self.assertLess(data["score"], 40)
            self.assertGreaterEqual(data["summary"]["fail"], 5)

    def test_email_dns_good_fixture_scores_100(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            j_out = Path(tmp) / "good.json"
            subprocess.run(
                [sys.executable, str(DNS_CLI), "--fixture", str(FIX / "sample-dns-good.json"), "--json-out", str(j_out)],
                check=True,
                capture_output=True,
                text=True,
            )
            data = json.loads(j_out.read_text(encoding="utf-8"))
            self.assertEqual(data["score"], 100)
            self.assertEqual(data["summary"]["fail"], 0)

    def test_email_dns_weak_fixture_flags_duplicate_spf_missing_dmarc_dkim(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            j_out = Path(tmp) / "weak.json"
            subprocess.run(
                [sys.executable, str(DNS_CLI), "--fixture", str(FIX / "sample-dns-weak.json"), "--json-out", str(j_out)],
                check=True,
                capture_output=True,
                text=True,
            )
            data = json.loads(j_out.read_text(encoding="utf-8"))
            self.assertLess(data["score"], 20)
            self.assertEqual(data["summary"]["fail"], 3)


if __name__ == "__main__":
    unittest.main()
