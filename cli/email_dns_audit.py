#!/usr/bin/env python3
"""
Zero-dependency Email DNS Deliverability Auditor (SPF / DKIM / DMARC / MX).
Uses Cloudflare DNS-over-HTTPS (no dnspython dependency) or offline JSON fixtures.

Usage:
  python3 email_dns_audit.py --domain example.com [--dkim-selector google] [--json-out report.json]
  python3 email_dns_audit.py --fixture fixtures/sample-dns-good.json
"""

from __future__ import annotations

import argparse
import json
import re
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any


def doh_query(name: str, qtype: str, timeout: int = 10) -> list[str]:
    url = f"https://cloudflare-dns.com/dns-query?name={urllib.parse.quote(name)}&type={urllib.parse.quote(qtype)}"
    req = urllib.request.Request(url, headers={"Accept": "application/dns-json", "User-Agent": "WindSeed-DNS-Audit/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    answers = data.get("Answer") or []
    out: list[str] = []
    for a in answers:
        val = str(a.get("data") or "").strip()
        if val.startswith('"') and val.endswith('"'):
            val = "".join(re.findall(r'"([^"]*)"', val))
        out.append(val)
    return out


def fetch_dns_bundle(domain: str, dkim_selector: str | None) -> dict[str, Any]:
    bundle: dict[str, Any] = {
        "domain": domain,
        "mx": doh_query(domain, "MX"),
        "txt": doh_query(domain, "TXT"),
        "dmarc_txt": doh_query(f"_dmarc.{domain}", "TXT"),
        "dkim_selector": dkim_selector or "",
        "dkim_txt": doh_query(f"{dkim_selector}._domainkey.{domain}", "TXT") if dkim_selector else [],
    }
    return bundle


def _estimate_spf_lookups(spf: str) -> int:
    tokens = spf.lower().split()
    count = 0
    for tok in tokens:
        clean = tok.lstrip("+-~?")
        if clean.startswith(("include:", "a", "mx", "ptr", "exists:", "redirect=")):
            if clean == "a" or clean.startswith("a:") or clean == "mx" or clean.startswith("mx:") or clean.startswith(("include:", "ptr", "exists:", "redirect=")):
                count += 1
    return count


def audit_dns_bundle(bundle: dict[str, Any]) -> dict[str, Any]:
    domain = str(bundle.get("domain") or "example.com").strip().lower()
    mx_records = [str(x) for x in (bundle.get("mx") or []) if str(x).strip()]
    txt_records = [str(x) for x in (bundle.get("txt") or []) if str(x).strip()]
    dmarc_records = [str(x) for x in (bundle.get("dmarc_txt") or []) if str(x).strip()]
    dkim_records = [str(x) for x in (bundle.get("dkim_txt") or []) if str(x).strip()]
    dkim_selector = str(bundle.get("dkim_selector") or "").strip()

    checks: list[dict[str, Any]] = []

    def add(cid: str, label: str, weight: int, status: str, detail: str, fix: str = "") -> None:
        checks.append({"id": cid, "label": label, "weight": weight, "status": status, "detail": detail, "fix": fix})

    # MX
    if mx_records:
        add("mx", "MX records present", 15, "pass", f"{len(mx_records)} MX record(s)")
    else:
        add("mx", "MX records present", 15, "warn", "No MX records found", f"Add MX records if {domain} receives replies or bounce reports.")

    # SPF
    spf_matches = [r for r in txt_records if r.lower().startswith("v=spf1")]
    if len(spf_matches) == 1:
        spf = spf_matches[0]
        lookups = _estimate_spf_lookups(spf)
        if "-all" in spf or "~all" in spf:
            if lookups <= 10:
                add("spf", "Single valid SPF record (<=10 lookups)", 25, "pass", f"{spf} (est. {lookups} lookups)")
            else:
                add("spf", "Single valid SPF record (<=10 lookups)", 25, "warn", f"Too many lookups (~{lookups}/10): {spf}", "Flatten or remove unused include: entries to stay within RFC 7208's 10-lookup limit.")
        else:
            add("spf", "Single valid SPF record (<=10 lookups)", 25, "warn", f"Permissive/missing qualifier: {spf}", "End your SPF record with ~all or -all instead of +all or ?all.")
    elif len(spf_matches) > 1:
        add("spf", "Single valid SPF record (<=10 lookups)", 25, "fail", f"Multiple SPF records ({len(spf_matches)}) cause PermError", "Merge all authorized senders into a single v=spf1 TXT record.")
    else:
        add("spf", "Single valid SPF record (<=10 lookups)", 25, "fail", "No SPF TXT record found", f'Add TXT on {domain}: "v=spf1 include:_spf.your-provider.com ~all"')

    # DMARC
    dmarc_matches = [r for r in dmarc_records if r.lower().startswith("v=dmarc1")]
    if len(dmarc_matches) == 1:
        dm = dmarc_matches[0]
        m_pol = re.search(r"\bp\s*=\s*(none|quarantine|reject)\b", dm, re.IGNORECASE)
        pol = m_pol.group(1).lower() if m_pol else "missing"
        has_rua = "rua=" in dm.lower()
        if pol in ("quarantine", "reject") and has_rua:
            add("dmarc", "DMARC enforced with reporting (rua)", 30, "pass", dm)
        elif pol in ("quarantine", "reject"):
            add("dmarc", "DMARC enforced with reporting (rua)", 30, "warn", f"Enforced (p={pol}) without rua=: {dm}", f"Add rua=mailto:dmarc@{domain} to receive aggregate failure reports.")
        elif pol == "none":
            add("dmarc", "DMARC enforced with reporting (rua)", 30, "warn", f"Monitor-only (p=none): {dm}", "After 14 days of clean reports, graduate to p=quarantine then p=reject.")
        else:
            add("dmarc", "DMARC enforced with reporting (rua)", 30, "fail", f"Invalid DMARC policy: {dm}", f'Set TXT on _dmarc.{domain}: "v=DMARC1; p=quarantine; rua=mailto:dmarc@{domain}; adkim=r; aspf=r"')
    elif len(dmarc_matches) > 1:
        add("dmarc", "DMARC enforced with reporting (rua)", 30, "fail", f"Multiple DMARC records ({len(dmarc_matches)})", "Keep strictly one v=DMARC1 TXT record on _dmarc subdomain.")
    else:
        add("dmarc", "DMARC enforced with reporting (rua)", 30, "fail", "No DMARC record on _dmarc subdomain", f'Add TXT on _dmarc.{domain}: "v=DMARC1; p=none; rua=mailto:dmarc@{domain}" (then promote to p=quarantine/reject).')

    # DKIM
    if dkim_selector:
        has_dkim = any("v=dkim1" in r.lower() or "p=" in r.lower() for r in dkim_records)
        if has_dkim:
            add("dkim", f"DKIM record ({dkim_selector}._domainkey)", 30, "pass", "Public DKIM key published")
        else:
            add("dkim", f"DKIM record ({dkim_selector}._domainkey)", 30, "fail", f"No DKIM TXT record for selector '{dkim_selector}'", "Publish the provider-issued CNAME/TXT DKIM key and verify selector spelling.")
    else:
        add("dkim", "DKIM selector check", 30, "warn", "Skipped (pass --dkim-selector to verify)", "Run again with --dkim-selector <selector> (e.g., google, resend, s1).")

    earned = sum(c["weight"] if c["status"] == "pass" else (c["weight"] * 0.5 if c["status"] == "warn" else 0.0) for c in checks)
    total = sum(c["weight"] for c in checks)
    score = round(100 * earned / total) if total else 0

    return {
        "domain": domain,
        "score": score,
        "summary": {
            "pass": sum(1 for c in checks if c["status"] == "pass"),
            "warn": sum(1 for c in checks if c["status"] == "warn"),
            "fail": sum(1 for c in checks if c["status"] == "fail"),
        },
        "checks": checks,
    }


def render_markdown(report: dict[str, Any]) -> str:
    s = report["summary"]
    lines = [
        f"# Email DNS Deliverability Report — {report['domain']}",
        "",
        f"- **Score:** `{report['score']} / 100`",
        f"- **Counts:** {s['pass']} pass · {s['warn']} warn · {s['fail']} fail",
        "",
        "| Check | Status | Detail | Recommended Fix |",
        "| --- | --- | --- | --- |",
    ]
    for c in report["checks"]:
        lines.append(f"| {c['label']} | {c['status'].upper()} | {c['detail']} | {c['fix'] or '—'} |")
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Audit domain MX, SPF, DKIM, and DMARC records.")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--domain", help="Domain to query via Cloudflare DNS-over-HTTPS")
    g.add_argument("--fixture", help="Offline JSON DNS fixture path")
    ap.add_argument("--dkim-selector", default="", help="Optional DKIM selector (e.g. google, resend, s1)")
    ap.add_argument("--out", help="Write Markdown report to file")
    ap.add_argument("--json-out", help="Write JSON report to file")
    args = ap.parse_args(argv)

    if args.fixture:
        bundle = json.loads(Path(args.fixture).read_text(encoding="utf-8"))
        if args.dkim_selector:
            bundle["dkim_selector"] = args.dkim_selector
    else:
        bundle = fetch_dns_bundle(args.domain.strip(), args.dkim_selector.strip() or None)

    report = audit_dns_bundle(bundle)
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
