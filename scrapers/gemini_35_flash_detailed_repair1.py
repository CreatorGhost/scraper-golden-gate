# AI-GENERATED SCRAPER - do not edit by hand; regenerate instead.
# model: gemini-3.5-flash  prompt: scrapers/prompts/detailed.txt + repair of gemini_35_flash_detailed  generated: 2026-12-25
# Saved verbatim from the model reply (code block only). Reviewed before running: see results/review.json

import html
import re
import urllib.parse


def scrape(html_str: str, url: str) -> dict:
    product_url = urllib.parse.urljoin(url, "")

    # --- TITLE ---
    title = None
    m_title = re.search(
        r"itemprop=[\"']name[\"'][^>]*>(.*?)</",
        html_str,
        re.DOTALL | re.IGNORECASE,
    )
    if not m_title:
        m_title = re.search(
            r"class=[\"'][^\"']*product_main[^\"']*[\"'][^>]*>.*?<h1[^>]*>(.*?)</h1>",
            html_str,
            re.DOTALL | re.IGNORECASE,
        )
    if not m_title:
        m_title = re.search(
            r"<h1[^>]*>(.*?)</h1>",
            html_str,
            re.DOTALL | re.IGNORECASE,
        )

    if m_title:
        raw_t = re.sub(r"<[^>]+>", "", m_title.group(1))
        title = html.unescape(raw_t).strip()

    # --- PRICE & CURRENCY ---
    price = None
    currency = None

    m_curr = re.search(
        r"itemprop=[\"']priceCurrency[\"'][^>]*content=[\"']([^\"']+)[\"']",
        html_str,
        re.IGNORECASE,
    )
    if not m_curr:
        m_curr = re.search(
            r"content=[\"']([^\"']+)[\"'][^>]*itemprop=[\"']priceCurrency[\"']",
            html_str,
            re.IGNORECASE,
        )
    if m_curr:
        currency = m_curr.group(1).strip()

    m_p = re.search(
        r"itemprop=[\"']price[\"'][^>]*content=[\"']([^\"']+)[\"']",
        html_str,
        re.IGNORECASE,
    )
    if not m_p:
        m_p = re.search(
            r"itemprop=[\"']price[\"'][^>]*>(.*?)</",
            html_str,
            re.DOTALL | re.IGNORECASE,
        )
    if not m_p:
        m_p = re.search(
            r"class=[\"'][^\"']*price_color[^\"']*[\"'][^>]*>(.*?)</",
            html_str,
            re.DOTALL | re.IGNORECASE,
        )
    if not m_p:
        m_p = re.search(
            r"class=[\"'][^\"']*price[^\"']*[\"'][^>]*>(.*?)</",
            html_str,
            re.DOTALL | re.IGNORECASE,
        )

    raw_price = m_p.group(1) if m_p else ""
    raw_price = html.unescape(re.sub(r"<[^>]+>", "", raw_price)).strip()

    if not currency and raw_price:
        if "£" in raw_price:
            currency = "GBP"
        elif "$" in raw_price:
            currency = "USD"
        elif "€" in raw_price:
            currency = "EUR"
        elif "¥" in raw_price:
            currency = "JPY"

    if raw_price:
        match = re.search(r"(\d{1,3}(?:,\d{3})*|\d+)(?:\.(\d+))?", raw_price)
        if match:
            whole = match.group(1).replace(",", "")
            frac = match.group(2)
            if frac is not None:
                price = f"{whole}.{frac}"
            else:
                price = f"{whole}.00"

    # --- IN_STOCK ---
    in_stock = None
    m_avail = re.search(
        r"class=[\"'][^\"']*availability[^\"']*[\"'][^>]*>(.*?)</p>",
        html_str,
        re.DOTALL | re.IGNORECASE,
    )
    if not m_avail:
        m_avail = re.search(
            r"<th>Availability</th>\s*<td>(.*?)</td>",
            html_str,
            re.DOTALL | re.IGNORECASE,
        )
    if not m_avail:
        m_avail = re.search(
            r"itemprop=[\"']availability[\"'][^>]*>(.*?)</",
            html_str,
            re.DOTALL | re.IGNORECASE,
        )

    if m_avail:
        avail_text = re.sub(r"<[^>]+>", "", m_avail.group(1)).lower()
        if (
            "in stock" in avail_text
            or "available" in avail_text
            or "instock" in avail_text
        ):
            in_stock = True
        elif "out of stock" in avail_text or "unavailable" in avail_text:
            in_stock = False

    if in_stock is None:
        if re.search(r"schema\.org/InStock", html_str, re.IGNORECASE):
            in_stock = True
        elif re.search(r"schema\.org/OutOfStock", html_str, re.IGNORECASE):
            in_stock = False

    # --- RATING ---
    rating = None
    m_word = re.search(
        r"class=[\"']star-rating\s+([A-Za-z]+)[\"']", html_str, re.IGNORECASE
    )
    if m_word:
        word_map = {
            "zero": 0,
            "one": 1,
            "two": 2,
            "three": 3,
            "four": 4,
            "five": 5,
        }
        w = m_word.group(1).lower()
        if w in word_map:
            rating = word_map[w]

    if rating is None:
        m_val = re.search(
            r"itemprop=[\"']ratingValue[\"'][^>]*content=[\"']([^\"']+)[\"']",
            html_str,
            re.IGNORECASE,
        )
        if not m_val:
            m_val = re.search(
                r"itemprop=[\"']ratingValue[\"'][^>]*>(.*?)</",
                html_str,
                re.IGNORECASE,
            )
        if m_val:
            try:
                rating = int(round(float(m_val.group(1).strip())))
            except ValueError:
                pass

    if rating is None:
        m_ratings_div = re.search(
            r"class=[\"'][^\"']*ratings[^\"']*[\"'][^>]*>(.*?)</div>",
            html_str,
            re.DOTALL | re.IGNORECASE,
        )
        if m_ratings_div:
            stars = re.findall(r"ws-icon-star", m_ratings_div.group(1))
            if stars:
                rating = len(stars)

    # --- CATEGORY ---
    category = None
    m_bc = re.search(
        r"<(?:ul|ol|nav)[^>]*class=[\"'][^\"']*breadcrumb[^\"']*[\"'][^>]*>(.*?)</(?:ul|ol|nav)>",
        html_str,
        re.DOTALL | re.IGNORECASE,
    )
    if m_bc:
        lis = re.findall(
            r"<li[^>]*>(.*?)</li>", m_bc.group(1), re.DOTALL | re.IGNORECASE
        )
        items = []
        for li in lis:
            t = html.unescape(re.sub(r"<[^>]+>", "", li)).strip()
            if t:
                items.append(t)

        if items and items[0].lower() == "home":
            items.pop(0)

        if items:
            if title and items[-1].lower() == title.lower():
                items.pop()
            elif len(items) > 1:
                items.pop()

        if items:
            category = items[-1]

    # --- IMAGE URL ---
    image_url = None
    m_img = re.search(
        r"<img[^>]+itemprop=[\"']image[\"'][^>]*src=[\"']([^\"']+)[\"']",
        html_str,
        re.IGNORECASE,
    )
    if not m_img:
        m_img = re.search(
            r"<img[^>]+src=[\"']([^\"']+)[\"'][^>]*itemprop=[\"']image[\"']",
            html_str,
            re.IGNORECASE,
        )
    if not m_img:
        m_img = re.search(
            r"id=[\"']product_gallery[\"'][^>]*>.*?<img[^>]*src=[\"']([^\"']+)[\"']",
            html_str,
            re.DOTALL | re.IGNORECASE,
        )
    if not m_img:
        m_img = re.search(
            r"<img[^>]+class=[\"'][^\"']*(?:thumbnail|img-responsive|img-fluid)[^\"']*[\"'][^>]*src=[\"']([^\"']+)[\"']",
            html_str,
            re.IGNORECASE,
        )

    if m_img:
        img_src = html.unescape(m_img.group(1).strip())
        image_url = urllib.parse.urljoin(url, img_src)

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
