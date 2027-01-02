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

## Live Web Scanner & Remote MCP Endpoint

Run these same SEO & email DNS checks without cloning, or connect them directly inside Claude Code / Cursor:

- **Free Remote MCP Server (no API key)**: https://mcp.windtask.com/ (`https://mcp.windtask.com/mcp`)
- **Automated SaaS Pricing & Audit Desk (TeardownDesk)**: https://audit.windtask.com/?utm_source=github&utm_medium=readme&utm_campaign=seo_email_cli_lite (custom `$20` competitor pack / `$100` full teardown)
- **Full 165-Check SEO & Email Deliverability Pack ($29 instant ZIP)**: https://audit.windtask.com/email-deliverability
- **MarketScope Remote MCP (2 free calls/day, no key · $19 pack / $19/mo)**: https://marketscope.windseed.app/#pricing — query 475k+ digital products (52 stores), 31.6k SaaS pricing pages, and 8M+ app store records.
- **Bulk Data APIs on Apify Store**: https://apify.com/windseed/saas-pricing-traffic-intelligence · **Niche Database ($9)**: https://windseed.app/niche-database

## Partner Tools

Disclosure: links below are partner links that help fund this free open-source tool at no extra cost to you.

- [Mailcoach](https://windseed.app/go/mailcoach?surface=github&placement=readme) — affordable email newsletters, drips, and transactional sends on your own domain.
- [Firecrawl](https://windseed.app/go/firecrawl?surface=github&placement=readme) — turn websites and sitemaps into clean Markdown for SEO and LLM audits.
- [Flare](https://windseed.app/go/flare?surface=github&placement=readme) — lightweight error tracking and alerting for shipping SaaS teams.

> Informational reference tooling only. Confirm final DNS, security header, and migration changes in staging before updating production domains.

## License

MIT License — see [LICENSE](LICENSE).
