import hashlib
import os
import time
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin
from datetime import datetime, timezone
import json
from pydantic import BaseModel, ValidationError

BASE_URL = "https://books.toscrape.com/catalogue/page-1.html"
CACHE_DIR = "cache"
USER_AGENT = "FlyrankInternshipA9/1.0 (+https://github.com/hamzawithpython/ai-backend-polite-scraper)"
TIMEOUT = 10
DELAY_SECONDS = 0.5

HEADERS = {"User-Agent": USER_AGENT}

CATALOGUE_START = "https://books.toscrape.com/catalogue/page-1.html"
MAX_PAGES = 3

CATALOGUE_START = "https://books.toscrape.com/catalogue/page-1.html"
MAX_PAGES = 3

OUTPUT_DIR = "output"

FAKE_URL = "https://books.toscrape.com/catalogue/this-book-does-not-exist_9999/index.html"

def _cache_path(url: str) -> str:
    """Deterministic cache filename for a URL. Same URL -> same file, always."""
    url_hash = hashlib.md5(url.encode("utf-8")).hexdigest()[:12]
    return os.path.join(CACHE_DIR, f"{url_hash}.html")

def fetch_page(url: str) -> tuple[str | None, str | None]:
    """Fetch a page's HTML, reading from cache when available.
    Returns (html, error_reason). Exactly one of the two is None.
    Retries once on 5xx; never retries 404/403."""
    os.makedirs(CACHE_DIR, exist_ok=True)
    cache_path = _cache_path(url)

    if os.path.exists(cache_path):
        print(f"CACHE HIT: {url}")
        with open(cache_path, "r", encoding="utf-8") as f:
            return f.read(), None

    for attempt in (1, 2):
        print(f"FETCHING (attempt {attempt}): {url}")
        try:
            response = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
        except requests.RequestException as e:
            return None, f"network error: {e}"

        response.encoding = "utf-8"
        time.sleep(DELAY_SECONDS)

        if response.status_code == 200:
            with open(cache_path, "w", encoding="utf-8") as f:
                f.write(response.text)
            return response.text, None

        if response.status_code in (404, 403):
            return None, f"HTTP {response.status_code} (not retryable)"

        if response.status_code >= 500 and attempt == 1:
            print(f"  got {response.status_code}, retrying once...")
            continue

        return None, f"HTTP {response.status_code}"

    return None, "HTTP 5xx after retry"

def parse_catalogue_page(html: str, page_url: str) -> tuple[list[str], str | None]:
    """Return (book detail URLs on this page, absolute URL of the 'next' page or None)."""
    soup = BeautifulSoup(html, "html.parser")

    book_urls = []
    for article in soup.select("article.product_pod"):
        link = article.select_one("h3 a")
        if link and link.get("href"):
            book_urls.append(urljoin(page_url, link["href"]))

    next_tag = soup.select_one("li.next a")
    next_url = urljoin(page_url, next_tag["href"]) if next_tag else None

    return book_urls, next_url

def discover_book_urls() -> list[tuple[str, str]]:
    """Walk catalogue pages via the site's own 'next' link, capped at MAX_PAGES.
    Returns (book_url, source_page) pairs so provenance survives."""
    seen = set()
    ordered_pairs = []
    current_url = CATALOGUE_START
    pages_visited = 0

    while current_url and pages_visited < MAX_PAGES:
        html, error = fetch_page(current_url)
        if html is None:
            print(f"SKIPPING catalogue page (failed): {current_url} - {error}")
            break
        book_urls, next_url = parse_catalogue_page(html, current_url)

        for url in book_urls:
            if url not in seen:
                seen.add(url)
                ordered_pairs.append((url, current_url))

        pages_visited += 1
        current_url = next_url

    return ordered_pairs

def parse_book_detail(html: str, product_url: str, source_page: str) -> dict:
    """Extract the 8 raw fields from a single book detail page."""
    soup = BeautifulSoup(html, "html.parser")

    title = soup.select_one("div.product_main h1").get_text(strip=True)

    price_text = soup.select_one("p.price_color").get_text(strip=True)

    availability_text = soup.select_one("p.availability").get_text(strip=True)

    rating_tag = soup.select_one("p.star-rating")
    # star-rating class looks like "star-rating Three" — the rating word is the 2nd class
    rating_text = rating_tag["class"][1] if rating_tag and len(rating_tag["class"]) > 1 else None

    desc_tag = soup.select_one("#product_description ~ p")
    description = desc_tag.get_text(strip=True) if desc_tag else None

    return {
        "title": title,
        "product_url": product_url,
        "price_text": price_text,
        "availability_text": availability_text,
        "rating_text": rating_text,
        "description": description,
        "source_page": source_page,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
    }


def extract_all_books(book_pairs: list[tuple[str, str]]) -> tuple[list[dict], list[str]]:
    """Fetch and parse every book detail page into a raw record.
    Returns (records, failed_urls) — one bad page never stops the rest."""
    records = []
    failed_urls = []
    for url, source_page in book_pairs:
        html, error = fetch_page(url)
        if html is None:
            print(f"  SKIPPING (failed): {url} — {error}")
            failed_urls.append(url)
            continue
        record = parse_book_detail(html, product_url=url, source_page=source_page)
        records.append(record)
    return records, failed_urls

class BookRecord(BaseModel):
    title: str
    product_url: str
    price_text: str
    price_gbp: float
    availability_text: str
    rating_text: str | None
    description: str | None
    source_page: str
    fetched_at: str


def normalize_price(price_text: str) -> float:
    """Strip the currency symbol and whitespace, parse to a float."""
    cleaned = price_text.replace("£", "").strip()
    return float(cleaned)  # raises ValueError on anything unparseable — caught by the caller


def validate_and_clean(records: list[dict]) -> tuple[list[dict], list[dict]]:
    """Run every raw record through normalization + schema validation.
    Returns (valid_records, error_records) — nothing bad reaches books.json."""
    valid_records = []
    error_records = []

    for record in records:
        try:
            price_gbp = normalize_price(record["price_text"])
            candidate = {**record, "price_gbp": price_gbp}
            validated = BookRecord(**candidate)
            valid_records.append(validated.model_dump())
        except (ValueError, ValidationError) as e:
            error_records.append({
                "product_url": record.get("product_url"),
                "reason": str(e),
                "raw_record": record,
            })

    return valid_records, error_records


def write_outputs(valid_records: list[dict], error_records: list[dict]) -> None:
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    with open(os.path.join(OUTPUT_DIR, "books.json"), "w", encoding="utf-8") as f:
        json.dump(valid_records, f, indent=2, ensure_ascii=False)

    with open(os.path.join(OUTPUT_DIR, "errors.json"), "w", encoding="utf-8") as f:
        json.dump(error_records, f, indent=2, ensure_ascii=False)

def write_run_report(start_time, discovered_count, records, error_records, failed_urls, cache_hits_before, cache_hits_after):
    report = {
        "start_time": start_time.isoformat(),
        "duration_seconds": round((datetime.now(timezone.utc) - start_time).total_seconds(), 2),
        "pages_discovered": discovered_count,
        "valid_records": len(records) - len(error_records),
        "invalid_records": len(error_records),
        "failed_pages": len(failed_urls),
        "failed_urls": failed_urls,
    }
    with open(os.path.join(OUTPUT_DIR, "run-report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    return report

if __name__ == "__main__":
    start_time = datetime.now(timezone.utc)

    urls = discover_book_urls()
    urls.append((FAKE_URL, "manual-test"))  # deliberately inject one broken URL
    print(f"Discovered {len(urls) - 1} unique book URLs across {MAX_PAGES} pages (+1 fake test URL)")

    records, failed_urls = extract_all_books(urls)
    print(f"Extracted {len(records)} raw records, {len(failed_urls)} failed")

    valid_records, error_records = validate_and_clean(records)
    write_outputs(valid_records, error_records)

    report = write_run_report(start_time, len(urls) - 1, records, error_records, failed_urls, None, None)
    print(f"Valid: {len(valid_records)}, Errors: {len(error_records)}, Failed pages: {len(failed_urls)}")
    print(report)