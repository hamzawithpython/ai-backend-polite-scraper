# Polite Scraper — Books to Scrape

## Target Classification

- **Target:** https://books.toscrape.com — a public sandbox site built explicitly for scraping practice (not a commercial/production site).
- **Scope:** First 3 catalogue pages only → 60 book detail pages.
- **robots.txt result:** No robots.txt file exists at https://books.toscrape.com/robots.txt (404). No explicit crawl restrictions are posted. This scraper still follows strict politeness rules (identifying user-agent, timeouts, rate limiting, caching) regardless of what robots.txt would have allowed.
- **Reuse statement:** I will not reuse this code against any other website without independently checking that site's robots.txt and terms of service first.

## How to Run

\`\`\`powershell
python -m venv venv
venv\Scripts\Activate.ps1
pip install -r requirements.txt
python scraper.py
\`\`\`

Outputs land in \`output/\`: \`books.json\` (60 validated records), \`errors.json\` (any records that failed validation), \`run-report.json\` (run summary). First run fetches and caches all pages; subsequent runs read from \`cache/\` and finish in seconds.

## Politeness Rules

- Identifying User-Agent: \`FlyrankInternshipA9/1.0\`, with a link back to this repo
- 10-second timeout on every request — never wait forever on a hung connection
- ≥500ms delay between real network requests (cache hits are exempt — the site should feel a development cycle once, not fifty times)
- Every response's status code is checked before any content is trusted or cached
- One retry on 5xx (server-side problem, worth a second try); 404 and 403 are never retried (retrying "doesn't exist" or "not welcome" helps no one)

## Ethics Note

books.toscrape.com is a public sandbox built specifically for scraping practice — no robots.txt exists (verified: returns 404), and the site's own purpose is to be scraped. This scraper was still built with production-grade politeness rules regardless, because that's the habit worth building, not something to switch on only when a robots.txt happens to demand it. This code will not be pointed at any other website without independently checking that site's robots.txt and terms of service first.

## Known Data Quirks

- One book's description field ("A Light in the Attic") contains source-level duplicated text, verified against the raw HTML — the site's own markup repeats the paragraph, not a parsing bug. Left as-is per the "extract what's there, never invent or fix text" rule.
- \`run-report.json\` will always show \`failed_pages: 1\` — a fake URL is deliberately injected on every run as a standing self-test of the error-handling path (see Stage 5).

## Sample Run Report

\`\`\`json
{
  "start_time": "2026-08-08T20:38:33.425339+00:00",
  "duration_seconds": 3.2,
  "pages_discovered": 60,
  "valid_records": 60,
  "invalid_records": 0,
  "failed_pages": 1,
  "failed_urls": ["https://books.toscrape.com/catalogue/this-book-does-not-exist_9999/index.html"]
}
\`\`\`