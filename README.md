# SEO & Email DNS Audit CLI (Lite)

Two zero-dependency **Python 3** command-line auditors (stdlib only — no `pip install` needed) plus a 20-check starter CSV covering core technical SEO and SPF/DKIM/DMARC checks.

- **Technical SEO On-Page Auditor** (`cli/seo_audit.py`): checks `<html lang>`, `<title>`, meta description, robots, viewport, canonical, `hreflang`, H1/H2 counts, image `alt` coverage, Open Graph tags, and JSON-LD blocks — against a live URL or local HTML file.
- **Email DNS Deliverability Auditor** (`cli/email_dns_audit.py`): queries MX, TXT (`v=spf1` record count + RFC 7208 10-lookup estimate), `_dmarc`, and `<selector>._domainkey` via Cloudflare DNS-over-HTTPS — or offline JSON fixtures.
- **20-Check Starter CSV** (`sample/free-20-audit-checks.csv`): 12 crawlability/canonical checks + 8 SPF/DKIM/DMARC checks.

## Quick Start

Requires Python 3.9+ with zero third-party packages.

```bash
# Audit a live page or local HTML fixture
python3 cli/seo_audit.py --url https://example.com --out report.md
python3 cli/seo_audit.py --html-file cli/fixtures/sample-page.html --base-url https://example.com

# Audit email DNS records via Cloudflare DoH or offline fixture
python3 cli/email_dns_audit.py --domain example.com --dkim-selector google --json-out dns.json
python3 cli/email_dns_audit.py --fixture cli/fixtures/sample-dns-good.json

# Run unit tests
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s cli/tests -v
```

## Lite (Free MIT) vs. Complete Audit Pack (2026)

| Included | Lite (This Repo — Free MIT) | [Complete Audit Pack (2026)](https://windseed.app/seo-deliverability-kit) |
| --- | :---: | :---: |
| `seo_audit.py` + `email_dns_audit.py` CLIs (stdlib Python) | Yes | Yes |
| Offline test fixtures + unit tests | Yes | Yes |
| Audit checklist items | 20 starter checks | **165 checks** (120 Technical SEO + 45 Email Deliverability) |
| 14-day domain warmup schedule CSV | — | Yes (14 rows) |
| Offline interactive HTML audit workbook (auto-save + CSV export) | — | Yes |
| 10 copy-paste production templates (`robots.txt`, Cloudflare security headers, JSON-LD, DMARC rollout, 301 migration, CWV, bulk-sender guide, client summary) | — | Yes |
| Instant ZIP delivery (no account wall) | Git clone | **[$21.75 launch ($29 regular w/ `WELCOME25`)](https://windseed.app/seo-deliverability-kit)** |

> Informational reference tooling only. Confirm final DNS, security header, and migration changes in staging before updating production domains.

## License

MIT License — see [LICENSE](LICENSE).
