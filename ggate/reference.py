"""Hand-written reference extractors used ONLY to build and cross-check the golden set.

Three independent views per product:
  A. the product page, parsed with a small DOM built on html.parser
  B. the listing / category page the product was found on (a different HTTP response)
  C. a second pass over the product page with plain regexes / a different block
     (books: the "Product Information" table; both sites: the <img> tag by regex)
A golden value is accepted only when the views that can see that field agree.
"""
import html as htmlmod
import re
from html.parser import HTMLParser
from urllib.parse import urljoin

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
RATING = {"One": 1, "Two": 2, "Three": 3, "Four": 4, "Five": 5}


class Node:
    __slots__ = ("tag", "attrs", "children", "parent")

    def __init__(self, tag, attrs, parent=None):
        self.tag, self.attrs, self.parent = tag, dict(attrs), parent
        self.children = []

    @property
    def classes(self):
        return (self.attrs.get("class") or "").split()

    def text(self):
        out = []
        def walk(n):
            for c in n.children:
                if isinstance(c, str):
                    out.append(c)
                else:
                    walk(c)
        walk(self)
        return re.sub(r"\s+", " ", "".join(out)).strip()

    def iter(self):
        for c in self.children:
            if isinstance(c, Node):
                yield c
                yield from c.iter()

    def find_all(self, tag=None, cls=None, **attrs):
        for n in self.iter():
            if tag and n.tag != tag:
                continue
            if cls and cls not in n.classes:
                continue
            if any(n.attrs.get(k) != v for k, v in attrs.items()):
                continue
            yield n

    def find(self, tag=None, cls=None, **attrs):
        return next(self.find_all(tag, cls, **attrs), None)


class _Builder(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("#root", {})
        self.cur = self.root

    def handle_starttag(self, tag, attrs):
        n = Node(tag, attrs, self.cur)
        self.cur.children.append(n)
        if tag not in VOID:
            self.cur = n

    def handle_startendtag(self, tag, attrs):
        self.cur.children.append(Node(tag, attrs, self.cur))

    def handle_endtag(self, tag):
        n = self.cur
        while n is not self.root and n.tag != tag:
            n = n.parent
        if n is not self.root:
            self.cur = n.parent

    def handle_data(self, data):
        self.cur.children.append(data)


def parse(html):
    b = _Builder()
    b.feed(html)
    b.close()
    return b.root


def split_price(text):
    m = re.search(r"([£$€])\s*([0-9][0-9,]*\.[0-9]{2})", text)
    if not m:
        return None, None
    return m.group(2).replace(",", ""), {"£": "GBP", "$": "USD", "€": "EUR"}[m.group(1)]


# ---------------------------------------------------------------- books.toscrape.com
def books_product_A(html, url):
    root = parse(html)
    main = root.find("div", cls="product_main")
    price, cur = split_price(main.find("p", cls="price_color").text())
    stars = main.find("p", cls="star-rating")
    crumbs = [li for li in root.find("ul", cls="breadcrumb").find_all("li")]
    gallery = root.find("div", id="product_gallery")
    img = gallery.find("img")
    return {
        "title": main.find("h1").text(),
        "price": price,
        "currency": cur,
        "in_stock": "In stock" in main.find("p", cls="availability").text(),
        "rating": RATING[[c for c in stars.classes if c != "star-rating"][0]],
        "category": crumbs[2].find("a").text(),
        "image_url": urljoin(url, img.attrs["src"]),
        "product_url": url,
    }


def books_product_C(html, url):
    """Product Information table + regexes; never touches the product_main block."""
    rows = dict(re.findall(r"<tr>\s*<th>([^<]+)</th>\s*<td>([^<]*)</td>\s*</tr>", html))
    price, cur = split_price(htmlmod.unescape(rows["Price (incl. tax)"]))
    img = re.search(r'<div class="item active">\s*<img src="([^"]+)"', html).group(1)
    return {
        "price": price,
        "currency": cur,
        "in_stock": rows["Availability"].strip().startswith("In stock"),
        "image_url": urljoin(url, img),
        "title": htmlmod.unescape(re.search(r'<img src="[^"]+" alt="([^"]*)"', html).group(1)),
    }


def books_listing_B(html, url):
    root = parse(html)
    category = root.find("div", cls="page-header").find("h1").text()
    out = {}
    for art in root.find_all("article", cls="product_pod"):
        a = art.find("h3").find("a")
        purl = urljoin(url, a.attrs["href"])
        price, cur = split_price(art.find("p", cls="price_color").text())
        stars = art.find("p", cls="star-rating")
        out[purl] = {
            "title": htmlmod.unescape(a.attrs["title"]),
            "price": price,
            "currency": cur,
            "in_stock": "In stock" in art.find("p", cls="availability").text(),
            "rating": RATING[[c for c in stars.classes if c != "star-rating"][0]],
            "category": category,
            "product_url": purl,
        }
    return out


# ---------------------------------------------------------------- webscraper.io static e-commerce
def ws_product_A(html, url):
    root = parse(html)
    card = root.find("div", cls="col-lg-9").find("div", cls="thumbnail")
    price_txt = card.find("span", itemprop="price").text()
    price, sym_cur = split_price(price_txt)
    meta_cur = card.find("meta", itemprop="priceCurrency").attrs["content"]
    assert sym_cur == meta_cur, (sym_cur, meta_cur)
    stars = list(card.find("div", cls="ratings").find_all("span", cls="ws-icon-star"))
    return {
        "title": card.find("h4", cls="title").text(),
        "price": price,
        "currency": meta_cur,
        "in_stock": None,      # the sandbox shows no availability on product pages
        "rating": len(stars),
        "category": None,      # no breadcrumb / active category on product pages
        "image_url": urljoin(url, card.find("img").attrs["src"]),
        "product_url": url,
    }


def ws_product_C(html, url):
    body = html[html.index('<div class="col-lg-9">'):]
    price = re.search(r'itemprop="price">\$([0-9,]+\.[0-9]{2})<', body).group(1).replace(",", "")
    title = re.search(r'<h4 class="title card-title" itemprop="name">([^<]*)</h4>', body).group(1)
    img = re.search(r'<img class="image[^"]*"[^>]*src="([^"]+)"', body).group(1)
    return {"price": price, "currency": "USD", "title": htmlmod.unescape(title).strip(),
            "image_url": urljoin(url, img), "rating": len(re.findall(r'class="ws-icon ws-icon-star"', body))}


def ws_listing_B(html, url):
    root = parse(html)
    category = root.find("h1", cls="page-header").text()
    out = {}
    for card in root.find_all("div", cls="thumbnail"):
        a = card.find("a", cls="title")
        purl = urljoin(url, a.attrs["href"])
        price, cur = split_price(card.find("span", itemprop="price").text())
        out[purl] = {
            "title": htmlmod.unescape(a.attrs["title"]),
            "price": price,
            "currency": card.find("meta", itemprop="priceCurrency").attrs["content"],
            "rating": int(next(p.attrs["data-rating"] for p in card.find_all("p") if "data-rating" in p.attrs)),
            "image_url": urljoin(url, card.find("img").attrs["src"]),
            "product_url": purl,
            "listing_category": category,
        }
    return out

