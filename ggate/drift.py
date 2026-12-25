"""Schema-drift mutations applied to cached HTML (in memory).

Each mutation simulates a site redesign that does NOT change the product data,
so the golden values stay the same and any score drop is a scraper regression.
Every mutation asserts that it actually changed each page it targets.
"""
import re

_WS_PRICE_H4 = re.compile(
    r'<h4 class="price float-end pull-right" itemprop="offers" itemscope itemtype="https://schema.org/Offer">\s*'
    r'<span itemprop="price">([^<]+)</span>\s*(<meta itemprop="priceCurrency" content="[A-Z]{3}">)\s*</h4>')
_BOOKS_MAIN_PRICE = re.compile(r'(<div class="col-sm-6 product_main">.*?)<p class="price_color">([^<]+)</p>', re.S)


def _sub_once(pattern, repl, html, flags=0):
    new, n = re.subn(pattern, repl, html, count=1, flags=flags)
    if n != 1:
        raise AssertionError(f"mutation did not apply: {pattern[:60]}")
    return new


def control_whitespace(html, site):
    """Cosmetic only: extra whitespace / newlines inside title and price. A good scraper must still PASS."""
    if site == "books":
        html = _sub_once(r"<h1>([^<]+)</h1>", r"<h1>\n    \1\n  </h1>", html)
        return _sub_once(r'<p class="price_color">([^<]+)</p>', r'<p class="price_color">\n  \1  \n</p>', html)
    html = _sub_once(r'(<h4 class="title card-title" itemprop="name">)([^<]+)(</h4>)', r"\1\n   \2 \n\3", html)
    return _sub_once(r'<span itemprop="price">([^<]+)</span>', r'<span itemprop="price"> \1 </span>', html)


def renamed_classes(html, site):
    """Front-end rename: books `price_color` -> `price-now`; webscraper `title card-title` -> `product-name`."""
    if site == "books":
        new = html.replace('class="price_color"', 'class="price-now"')
    else:
        new = html.replace('class="title card-title"', 'class="product-name"')
    if new == html:
        raise AssertionError("rename did not apply")
    return new


def moved_price(html, site):
    """Layout change: the main price leaves the product header and moves to a buy box lower on the page.
    books: to a sticky buy bar at the end of <body> (after 'Products you recently viewed').
    webscraper: the price <h4 itemprop=offers> becomes <div class="buy-box"><span class="amount">..."""
    if site == "books":
        m = _BOOKS_MAIN_PRICE.search(html)
        if not m:
            raise AssertionError("books price not found")
        html = html[:m.start()] + m.group(1) + html[m.end():]
        bar = f'<div class="buy-bar"><p class="price_color">{m.group(2)}</p></div>\n'
        return _sub_once(r"</body>", bar + "</body>", html)
    m = _WS_PRICE_H4.search(html)
    if not m:
        raise AssertionError("webscraper price block not found")
    html = html[:m.start()] + html[m.end():]
    box = f'<div class="buy-box"><span class="amount">{m.group(1)}</span>{m.group(2)}</div>\n'
    return _sub_once(r'(<div class="ratings")', box + r"\1", html)


MUTATIONS = {
    "control_whitespace": control_whitespace,
    "renamed_classes": renamed_classes,
    "moved_price": moved_price,
}
