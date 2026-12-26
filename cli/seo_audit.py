#!/usr/bin/env python3
"""
Zero-dependency Technical SEO On-Page Auditor (Python 3 stdlib only).

Usage:
  python3 seo_audit.py --url https://example.com [--out report.md] [--json-out report.json]
  python3 seo_audit.py --html-file fixtures/sample-page.html [--base-url https://example.com]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from typing import Any


class _PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.html_lang: str = ""
        self.in_title: bool = False
        self.title_parts: list[str] = []
        self.meta_description: str = ""
        self.meta_robots: str = ""
        self.viewport: str = ""
        self.canonicals: list[str] = []
        self.hreflangs: list[tuple[str, str]] = []
        self.h1_count: int = 0
        self.h2_count: int = 0
        self.img_total: int = 0
        self.img_missing_alt: int = 0
        self.in_jsonld: bool = False
        self.jsonld_buf: list[str] = []
        self.jsonld_blocks: list[str] = []
        self.og_title: str = ""
        self.og_image: str = ""

    def handle_starttag(self, tag: str, attrs_list: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        attrs = {k.lower(): (v or "").strip() for k, v in attrs_list}
        if t == "html" and not self.html_lang:
            self.html_lang = attrs.get("lang", "")
        elif t == "title":
            self.in_title = True
        elif t == "meta":
            name = attrs.get("name", "").lower()
            prop = attrs.get("property", "").lower()
            content = attrs.get("content", "")
            if name == "description" and not self.meta_description:
                self.meta_description = content
            elif name == "robots":
                self.meta_robots = (self.meta_robots + " " + content).strip()
            elif name == "viewport":
                self.viewport = content
            elif prop == "og:title":
                self.og_title = content
            elif prop == "og:image":
                self.og_image = content
        elif t == "link":
            rel = attrs.get("rel", "").lower().split()
            href = attrs.get("href", "")
            if "canonical" in rel and href:
                self.canonicals.append(href)
            if "alternate" in rel and attrs.get("hreflang"):
                self.hreflangs.append((attrs["hreflang"], href))
        elif t == "h1":
            self.h1_count += 1
        elif t == "h2":
            self.h2_count += 1
        elif t == "img":
            self.img_total += 1
            if "alt" not in attrs:
                self.img_missing_alt += 1
        elif t == "script" and attrs.get("type", "").lower() == "application/ld+json":
            self.in_jsonld = True
            self.jsonld_buf = []

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t == "title":
            self.in_title = False
        elif t == "script" and self.in_jsonld:
            self.in_jsonld = False
            raw = "".join(self.jsonld_buf).strip()
            if raw:
                self.jsonld_blocks.append(raw)
            self.jsonld_buf = []

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title_parts.append(data)
        if self.in_jsonld:
            self.jsonld_buf.append(data)


def audit_html(html_text: str, *, target: str, status_code: int = 200, final_url: str = "") -> dict[str, Any]:
    parser = _PageParser()
    parser.feed(html_text)
    title = re.sub(r"\s+", " ", "".join(parser.title_parts)).strip()
    desc = re.sub(r"\s+", " ", parser.meta_description).strip()
    robots = parser.meta_robots.lower()
    canonical = parser.canonicals[0] if parser.canonicals else ""
    effective_url = final_url or target

    checks: list[dict[str, Any]] = []

    def add(check_id: str, label: str, weight: int, status: str, detail: str, fix: str = "") -> None:
        checks.append(
            {"id": check_id, "label": label, "weight": weight, "status": status, "detail": detail, "fix": fix}
        )

    # 1. HTTP Status
    if 200 <= status_code < 300:
        add("http_status", "HTTP status 2xx", 10, "pass", f"Status {status_code}")
    else:
        add("http_status", "HTTP status 2xx", 10, "fail", f"Status {status_code}", "Ensure indexable page returns HTTP 200 directly.")

    # 2. Title length
    if 30 <= len(title) <= 65:
        add("title_tag", "Title tag length (30–65 chars)", 12, "pass", f"{len(title)} chars: {title}")
    elif title:
        add("title_tag", "Title tag length (30–65 chars)", 12, "warn", f"{len(title)} chars: {title}", "Keep unique title around 45–62 characters to avoid SERP truncation.")
    else:
        add("title_tag", "Title tag length (30–65 chars)", 12, "fail", "Missing <title>", "Add a unique descriptive <title> tag.")

    # 3. Meta description
    if 110 <= len(desc) <= 165:
        add("meta_description", "Meta description length (110–165 chars)", 10, "pass", f"{len(desc)} chars")
    elif desc:
        add("meta_description", "Meta description length (110–165 chars)", 10, "warn", f"{len(desc)} chars", "Tighten description to 125–155 characters summarizing user benefit.")
    else:
        add("meta_description", "Meta description length (110–165 chars)", 10, "fail", "Missing meta description", "Add a unique meta description for search snippets.")

    # 4. Canonical
    if len(parser.canonicals) == 1 and canonical.startswith(("http://", "https://")):
        same = not effective_url.startswith("http") or (canonical.rstrip("/") == effective_url.rstrip("/"))
        add(
            "canonical",
            "Single HTTPS canonical tag",
            12,
            "pass" if same else "warn",
            f"Canonical: {canonical}",
            "" if same else "Verify canonical matches the preferred live URL verbatim.",
        )
    elif len(parser.canonicals) > 1:
        add("canonical", "Single HTTPS canonical tag", 12, "fail", f"Found {len(parser.canonicals)} canonical tags", "Emit exactly one canonical link tag.")
    else:
        add("canonical", "Single HTTPS canonical tag", 12, "fail", "Missing canonical URL", "Add a self-referencing HTTPS <link rel=\"canonical\">.")

    # 5. Noindex trap
    if "noindex" in robots:
        add("robots_index", "No accidental noindex directive", 15, "fail", f"meta robots={parser.meta_robots}", "Remove noindex if this page should rank in Google.")
    else:
        add("robots_index", "No accidental noindex directive", 15, "pass", parser.meta_robots or "index, follow (default)")

    # 6. H1 count
    if parser.h1_count == 1:
        add("h1_single", "Single semantic <h1>", 8, "pass", "1 <h1> found")
    elif parser.h1_count == 0:
        add("h1_single", "Single semantic <h1>", 8, "fail", "No <h1> found", "Add one clear primary <h1> heading.")
    else:
        add("h1_single", "Single semantic <h1>", 8, "warn", f"{parser.h1_count} <h1> tags found", "Use a single primary <h1> per page for clear hierarchy.")

    # 7. HTML lang
    if parser.html_lang:
        add("html_lang", "<html lang> declared", 6, "pass", f"lang={parser.html_lang}")
    else:
        add("html_lang", "<html lang> declared", 6, "fail", "Missing lang attribute", "Set <html lang=\"en\"> (or matching locale).")

    # 8. Mobile viewport
    if "width=device-width" in parser.viewport.lower():
        add("viewport", "Responsive viewport meta", 8, "pass", parser.viewport)
    else:
        add("viewport", "Responsive viewport meta", 8, "fail", "Missing width=device-width", "Add <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">.")

    # 9. Image alt attributes
    if parser.img_total == 0 or parser.img_missing_alt == 0:
        add("img_alt", "Image alt attributes", 6, "pass", f"{parser.img_total} image(s), 0 missing alt")
    else:
        add("img_alt", "Image alt attributes", 6, "warn", f"{parser.img_missing_alt}/{parser.img_total} images missing alt", "Add descriptive alt text (or alt=\"\" for decorative images).")

    # 10. Structured data JSON-LD
    if not parser.jsonld_blocks:
        add("jsonld", "Valid JSON-LD structured data", 7, "warn", "No JSON-LD block found", "Add Article/SoftwareApplication/FAQPage JSON-LD matching visible text.")
    else:
        invalid = 0
        for block in parser.jsonld_blocks:
            try:
                json.loads(block)
            except json.JSONDecodeError:
                invalid += 1
        if invalid == 0:
            add("jsonld", "Valid JSON-LD structured data", 7, "pass", f"{len(parser.jsonld_blocks)} valid block(s)")
        else:
            add("jsonld", "Valid JSON-LD structured data", 7, "fail", f"{invalid}/{len(parser.jsonld_blocks)} invalid JSON-LD block(s)", "Fix malformed JSON syntax inside <script type=\"application/ld+json\">.")

    # 11. Open Graph
    if parser.og_title and parser.og_image:
        add("open_graph", "Open Graph title & image", 6, "pass", "og:title and og:image present")
    else:
        add("open_graph", "Open Graph title & image", 6, "warn", "Missing og:title or og:image", "Add og:title and og:image for clean link previews.")

    earned = 0.0
    total = 0.0
    for c in checks:
        total += c["weight"]
        if c["status"] == "pass":
            earned += c["weight"]
        elif c["status"] == "warn":
            earned += c["weight"] * 0.5
    score = round(100 * earned / total) if total else 0

    return {
        "target": target,
        "final_url": effective_url,
        "status_code": status_code,
        "score": score,
        "summary": {
            "pass": sum(1 for c in checks if c["status"] == "pass"),
            "warn": sum(1 for c in checks if c["status"] == "warn"),
            "fail": sum(1 for c in checks if c["status"] == "fail"),
            "hreflang_count": len(parser.hreflangs),
        },
        "checks": checks,
    }


def fetch_url(url: str, timeout: int = 15) -> tuple[int, str, str]:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ValueError("Only http:// and https:// URLs are allowed.")
    req = urllib.request.Request(url, headers={"User-Agent": "WindSeed-SEO-Auditor/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.geturl(), resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        return e.code, url, e.read().decode("utf-8", errors="replace")


def render_markdown(report: dict[str, Any]) -> str:
    s = report["summary"]
    lines = [
        f"# Technical SEO Audit Report — {report['target']}",
        "",
        f"- **Score:** `{report['score']} / 100`",
        f"- **HTTP Status:** `{report['status_code']}`",
        f"- **Counts:** {s['pass']} pass · {s['warn']} warn · {s['fail']} fail · {s['hreflang_count']} hreflang tag(s)",
        "",
        "| Check | Status | Detail | Recommended Fix |",
        "| --- | --- | --- | --- |",
    ]
    for c in report["checks"]:
        lines.append(f"| {c['label']} | {c['status'].upper()} | {c['detail']} | {c['fix'] or '—'} |")
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Audit HTML on-page Technical SEO factors.")
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument("--url", help="Live HTTPS/HTTP page URL to fetch and audit")
    group.add_argument("--html-file", help="Local HTML file to audit offline")
    ap.add_argument("--base-url", default="", help="Expected canonical URL when auditing offline")
    ap.add_argument("--out", help="Write Markdown report to file")
    ap.add_argument("--json-out", help="Write JSON report to file")
    args = ap.parse_args(argv)

    if args.html_file:
        p = Path(args.html_file)
        html_text = p.read_text(encoding="utf-8")
        report = audit_html(html_text, target=str(p), status_code=200, final_url=args.base_url or "")
    else:
        code, final_url, html_text = fetch_url(args.url)
        report = audit_html(html_text, target=args.url, status_code=code, final_url=final_url)

    md = render_markdown(report)
    if args.out:
        Path(args.out).write_text(md, encoding="utf-8")
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(report, indent=2), encoding="utf-8")
    if not args.out:
        print(md)
    else:
        print(f"Score {report['score']}/100 -> wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
