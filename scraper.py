import hashlib
import os
import time
import requests

BASE_URL = "https://books.toscrape.com/catalogue/page-1.html"
CACHE_DIR = "cache"
USER_AGENT = "FlyrankInternshipA9/1.0 (+https://github.com/hamzawithpython/ai-backend-polite-scraper)"
TIMEOUT = 10
DELAY_SECONDS = 0.5

HEADERS = {"User-Agent": USER_AGENT}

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

if __name__ == "__main__":
    html = fetch_page(BASE_URL)
    print(f"Fetched {len(html)} characters from {BASE_URL}")