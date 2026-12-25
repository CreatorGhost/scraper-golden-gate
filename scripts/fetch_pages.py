"""Polite fetcher for the two public scraping sandboxes used by this project.

Usage:  python3 -I scripts/fetch_pages.py CACHE_DIR

* Only fetches books.toscrape.com and webscraper.io/test-sites/e-commerce/static
  (both are sites built for scraping practice).
* Respects robots.txt (checked with urllib.robotparser before every request).
* One request at a time, DELAY seconds apart, generic User-Agent.
* Everything is cached in CACHE_DIR (one file per URL + manifest.json);
  re-running never re-fetches a cached URL.
* Fetched HTML is treated as data: it is only regex-scanned for product links.
"""
import hashlib
import json
import re
import sys
import time
import urllib.parse
import urllib.request
import urllib.robotparser
from pathlib import Path

UA = "scraper-golden-gate/0.1 (practice-sandbox evaluation; low rate)"
DELAY = 1.5
ALLOWED_PREFIXES = (
    "https://books.toscrape.com/",
    "https://webscraper.io/test-sites/e-commerce/static",
)

# Listing pages -> every product linked from them becomes a golden page.
BOOKS_LISTINGS = [
    ("Travel", "https://books.toscrape.com/catalogue/category/books/travel_2/index.html"),
    ("Poetry", "https://books.toscrape.com/catalogue/category/books/poetry_23/index.html"),
]
WS_BASE = "https://webscraper.io/test-sites/e-commerce/static"
WS_LISTINGS = [("Tablets", f"{WS_BASE}/computers/tablets?page={i}") for i in range(1, 5)] + [
    ("Touch", f"{WS_BASE}/phones/touch?page={i}") for i in range(1, 3)
]

# Held-out pages shown to the LLM as examples. They are NOT in the golden set,
# so generated scrapers are scored on pages they have never seen.
SAMPLE_URLS = [
    "https://books.toscrape.com/catalogue/sharp-objects_997/index.html",   # category Mystery
    f"{WS_BASE}/product/60",                                              # a laptop
]

_robots = {}


def robots_ok(url):
    parts = urllib.parse.urlsplit(url)
    root = f"{parts.scheme}://{parts.netloc}"
    if root not in _robots:
        rp = urllib.robotparser.RobotFileParser()
        rp.set_url(root + "/robots.txt")
        try:
            rp.read()  # a 404 robots.txt means "everything allowed"
        except Exception:
            rp.disallow_all = True
        _robots[root] = rp
    return _robots[root].can_fetch(UA, url)


class Cache:
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.manifest_path = self.root / "manifest.json"
        self.manifest = json.loads(self.manifest_path.read_text()) if self.manifest_path.exists() else {}
        self.requests = 0

    def get(self, url):
        if not url.startswith(ALLOWED_PREFIXES):
            raise ValueError(f"refusing non-sandbox URL: {url}")
        if url in self.manifest:
            return (self.root / self.manifest[url]["file"]).read_text(encoding="utf-8")
        if not robots_ok(url):
            raise PermissionError(f"robots.txt disallows {url}")
        time.sleep(DELAY)
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read()
            status = r.status
        self.requests += 1
        html = raw.decode("utf-8")  # both sandboxes serve UTF-8
        name = hashlib.sha1(url.encode()).hexdigest()[:16] + ".html"
        (self.root / name).write_text(html, encoding="utf-8")
        self.manifest[url] = {"file": name, "status": status, "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        self.manifest_path.write_text(json.dumps(self.manifest, indent=1))
        print(f"fetched {status} {url}", file=sys.stderr)
        return html


def books_product_links(listing_url, html):
    hrefs = re.findall(r'<h3><a href="([^"]+)"', html)
    return [urllib.parse.urljoin(listing_url, h) for h in hrefs]


def ws_product_links(listing_url, html):
    hrefs = re.findall(r'href="(/test-sites/e-commerce/static/product/\d+)"\s+class="title"', html)
    return [urllib.parse.urljoin(listing_url, h) for h in hrefs]


def main(cache_dir):
    cache = Cache(cache_dir)
    plan = {"listings": [], "products": []}
    for site, listings, finder in (("books", BOOKS_LISTINGS, books_product_links), ("webscraper", WS_LISTINGS, ws_product_links)):
        for category, lurl in listings:
            html = cache.get(lurl)
            links = finder(lurl, html)
            plan["listings"].append({"site": site, "category": category, "url": lurl, "products": links})
            for p in links:
                if p not in plan["products"]:
                    plan["products"].append(p)
    for p in plan["products"]:
        cache.get(p)
    for s in SAMPLE_URLS:
        assert s not in plan["products"], s
        cache.get(s)
    plan["samples"] = SAMPLE_URLS
    (Path(cache_dir) / "plan.json").write_text(json.dumps(plan, indent=1))
    print(f"done: {len(plan['listings'])} listing pages, {len(plan['products'])} product pages, "
          f"{cache.requests} new HTTP requests", file=sys.stderr)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python3 -I scripts/fetch_pages.py CACHE_DIR")
    main(sys.argv[1])
