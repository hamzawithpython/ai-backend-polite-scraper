import hashlib
import os
import time
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin

BASE_URL = "https://books.toscrape.com/catalogue/page-1.html"
CACHE_DIR = "cache"
USER_AGENT = "FlyrankInternshipA9/1.0 (+https://github.com/hamzawithpython/ai-backend-polite-scraper)"
TIMEOUT = 10
DELAY_SECONDS = 0.5

HEADERS = {"User-Agent": USER_AGENT}

CATALOGUE_START = "https://books.toscrape.com/catalogue/page-1.html"
MAX_PAGES = 3

def _cache_path(url: str) -> str:
    """Deterministic cache filename for a URL. Same URL -> same file, always."""
    url_hash = hashlib.md5(url.encode("utf-8")).hexdigest()[:12]
    return os.path.join(CACHE_DIR, f"{url_hash}.html")

def fetch_page(url: str) -> str:
    """Fetch a page's HTML, reading from on-disk cache when available."""
    os.makedirs(CACHE_DIR, exist_ok=True)
    cache_path = _cache_path(url)

    if os.path.exists(cache_path):
        print(f"CACHE HIT: {url}")
        with open(cache_path, "r", encoding="utf-8") as f:
            return f.read()

    print(f"FETCHING: {url}")
    response = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
    time.sleep(DELAY_SECONDS) #politeness delay - only applied to real network hits.

    if response.status_code != 200:
        raise RuntimeError(f"Failed fetch ({response.status_code}): {url}")

    with open(cache_path, "w", encoding="utf-8") as f:
        f.write(response.text)

    return response.text

from bs4 import BeautifulSoup
from urllib.parse import urljoin

CATALOGUE_START = "https://books.toscrape.com/catalogue/page-1.html"
MAX_PAGES = 3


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

def discover_book_urls() -> list[str]:
    """Walk catalogue pages via the site's own 'next' link, capped at MAX_PAGES."""
    seen = set()
    ordered_urls = []
    current_url = CATALOGUE_START
    pages_visited = 0

    while current_url and pages_visited < MAX_PAGES:
        html = fetch_page(current_url)
        book_urls, next_url = parse_catalogue_page(html, current_url)

        for url in book_urls:
            if url not in seen:
                seen.add(url)
                ordered_urls.append(url)

        pages_visited += 1
        current_url = next_url

    return ordered_urls

if __name__ == "__main__":
    urls = discover_book_urls()
    print(f"Discovered {len(urls)} unique book URLs across {MAX_PAGES} pages")