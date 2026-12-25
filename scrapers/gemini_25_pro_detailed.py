# AI-GENERATED SCRAPER - do not edit by hand; regenerate instead.
# model: gemini-2.5-pro  prompt: scrapers/prompts/detailed.txt  generated: 2026-12-25
# Saved verbatim from the model reply (code block only). Reviewed before running: see results/review.json

import html
import re
import urllib.parse
from html.parser import HTMLParser


def scrape(html_str: str, url: str) -> dict:
    # 1. Product URL
    product_url = url.strip()

    # 2. Title
    title = None
    # Check for itemprop="name" inside product container / title class
    m = re.search(
        r'<[^>]+(?:class="[^"]*title[^"]*"[^>]*itemprop="name"|itemprop="name"[^>]*class="[^"]*title[^"]*")[^>]*>(.*?)</',
        html_str,
        re.DOTALL | re.IGNORECASE,
    )
    if not m:
        # Check inside .product_main h1 (Books to Scrape)
        m = re.search(
            r'class="[^"]*product_main[^"]*"[^>]*>.*?<h1>(.*?)</h1>',
            html_str,
            re.DOTALL | re.IGNORECASE,
        )
    if not m:
        # Check general itemprop="name" within an article/product context
        m = re.search(
            r'<h[1-4][^>]*itemprop="name"[^>]*>(.*?)</h[1-4]>',
            html_str,
            re.DOTALL | re.IGNORECASE,
        )
    if m:
        clean_title = re.sub(r"<[^>]+>", "", m.group(1))
        title = html.unescape(clean_title).strip()

    # 3. Currency & Price
    price = None
    currency = None

    # Currency from meta tag
    m_curr = re.search(
        r'<meta[^>]+itemprop="priceCurrency"[^>]+content="([A-Z]{3})"',
        html_str,
        re.IGNORECASE,
    )
    if not m_curr:
        m_curr = re.search(
            r'content="([A-Z]{3})"[^>]+itemprop="priceCurrency"',
            html_str,
            re.IGNORECASE,
        )
    if m_curr:
        currency = m_curr.group(1).strip()

    # Price from itemprop="price"
    m_price = re.search(
        r'itemprop="price"[^>]*>(.*?)</', html_str, re.DOTALL | re.IGNORECASE
    )
    if not m_price:
        # Check class="price_color" (Books to Scrape)
        m_price = re.search(
            r'class="[^"]*price_color[^"]*"[^>]*>(.*?)</',
            html_str,
            re.DOTALL | re.IGNORECASE,
        )
    if not m_price:
        # Check class="price"
        m_price = re.search(
            r'class="[^"]*\bprice\b[^"]*"[^>]*>(.*?)</',
            html_str,
            re.DOTALL | re.IGNORECASE,
        )

    if m_price:
        raw_price = re.sub(r"<[^>]+>", "", m_price.group(1)).strip()
        raw_price = html.unescape(raw_price)

        if not currency:
            if "£" in raw_price:
                currency = "GBP"
            elif "$" in raw_price:
                currency = "USD"
            elif "€" in raw_price:
                currency = "EUR"

        val_match = re.search(r"(\d+(?:[.,]\d+)?)", raw_price.replace(",", ""))
        if val_match:
            price = val_match.group(1)

    # 4. In stock
    in_stock = None
    # Check for availability block or text
    avail_match = re.search(
        r'(?:class="[^"]*(?:availability|instock)[^"]*"[^>]*>|<th>Availability</th>\s*<td>)(.*?)</(?:p|td)>',
        html_str,
        re.DOTALL | re.IGNORECASE,
    )
    if avail_match:
        avail_text = re.sub(
            r"<[^>]+>", " ", avail_match.group(1)
        ).strip().lower()
        if "in stock" in avail_text or "available" in avail_text:
            in_stock = True
        elif "out of stock" in avail_text or "unavailable" in avail_text:
            in_stock = False

    # 5. Rating
    rating = None
    # Text rating (e.g. star-rating Four)
    m_star_text = re.search(
        r'class="[^"]*star-rating\s+([A-Za-z]+)[^"]*"',
        html_str,
        re.IGNORECASE,
    )
    word_map = {
        "zero": 0,
        "one": 1,
        "two": 2,
        "three": 3,
        "four": 4,
        "five": 5,
    }
    if m_star_text and m_star_text.group(1).lower() in word_map:
        rating = word_map[m_star_text.group(1).lower()]
    else:
        # Count star icons in ratings container
        m_ratings_div = re.search(
            r'<div[^>]+class="[^"]*ratings[^"]*"[^>]*>(.*?)</div>',
            html_str,
            re.DOTALL | re.IGNORECASE,
        )
        if m_ratings_div:
            stars = re.findall(
                r'ws-icon-star\b', m_ratings_div.group(1), re.IGNORECASE
            )
            if stars:
                rating = len(stars)

    # 6. Category
    category = None
    # Extract from breadcrumb if available
    m_bread = re.search(
        r'<ul[^>]+class="[^"]*breadcrumb[^"]*"[^>]*>(.*?)</ul>',
        html_str,
        re.DOTALL | re.IGNORECASE,
    )
    if m_bread:
        items = re.findall(
            r"<li[^>]*>(.*?)</li>", m_bread.group(1), re.DOTALL | re.IGNORECASE
        )
        crumbs = []
        for item in items:
            text = re.sub(r"<[^>]+>", "", item).strip()
            text = html.unescape(text)
            if text:
                crumbs.append(text)

        # Remove product title if it's the last crumb
        if crumbs and title and crumbs[-1].lower() == title.lower():
            crumbs.pop()

        # The specific product category is the last remaining crumb
        # Exclude root/home breadcrumb
        if crumbs and crumbs[-1].lower() not in ("home", "index", "main"):
            category = crumbs[-1]

    # 7. Image URL
    image_url = None
    # Look for itemprop="image"
    m_img = re.search(
        r'<img[^>]+itemprop="image"[^>]+src="([^"]+)"',
        html_str,
        re.IGNORECASE,
    )
    if not m_img:
        m_img = re.search(
            r'<img[^>]+src="([^"]+)"[^>]+itemprop="image"',
            html_str,
            re.IGNORECASE,
        )
    if not m_img:
        # Look inside carousel / product gallery
        m_gallery = re.search(
            r'id="product_gallery"[^>]*>.*?<img[^>]+src="([^"]+)"',
            html_str,
            re.DOTALL | re.IGNORECASE,
        )
        if m_gallery:
            m_img = m_gallery
    if not m_img:
        # Look inside item active
        m_active = re.search(
            r'class="[^"]*\bitem active\b[^"]*"[^>]*>.*?<img[^>]+src="([^"]+)"',
            html_str,
            re.DOTALL | re.IGNORECASE,
        )
        if m_active:
            m_img = m_active

    if m_img:
        raw_img_src = m_img.group(1).strip()
        image_url = urllib.parse.urljoin(url, raw_img_src)

    return {
        "title": title,
        "price": price,
        "currency": currency,
        "in_stock": in_stock,
        "rating": rating,
        "category": category,
        "image_url": image_url,
        "product_url": product_url,
    }
