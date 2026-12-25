"""Field normalisers. Pure functions, no I/O.

"Exact" match compares the scraper's raw value with the golden value as stored.
"Normalised" match compares both after the normaliser for that field, so
"£51.77", 51.77 and " 51.77 " all count as the same price, but 51.70 does not.
"""
import html
import posixpath
import re
import unicodedata
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from urllib.parse import urljoin, urlsplit, urlunsplit

FIELDS = ["title", "price", "currency", "in_stock", "rating", "category", "image_url", "product_url"]

_WS = re.compile(r"\s+")
CURRENCY_SYMBOLS = {"£": "GBP", "$": "USD", "US$": "USD", "€": "EUR", "¥": "JPY", "₹": "INR"}
ISO_CODES = {"GBP", "USD", "EUR", "JPY", "INR", "CAD", "AUD", "CHF"}
RATING_WORDS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5}
TRUE_WORDS = {"true", "yes", "1", "in stock", "instock", "available", "https://schema.org/instock", "http://schema.org/instock"}
FALSE_WORDS = {"false", "no", "0", "out of stock", "outofstock", "sold out", "unavailable",
               "https://schema.org/outofstock", "http://schema.org/outofstock"}


def blank_to_none(v):
    if v is None:
        return None
    if isinstance(v, str) and not v.strip():
        return None
    return v


def norm_text(v):
    v = blank_to_none(v)
    if v is None:
        return None
    s = unicodedata.normalize("NFKC", html.unescape(str(v)))
    return _WS.sub(" ", s).strip() or None


def norm_category(v):
    s = norm_text(v)
    return s.casefold() if s else None


def norm_price(v):
    """Return a Decimal with 2 places, or None. Accepts 51.77, '51.77', '£51.77', '1,099.99', '51,77 €'."""
    v = blank_to_none(v)
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float, Decimal)):
        try:
            return Decimal(str(v)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        except InvalidOperation:
            return None
    s = re.sub(r"[^0-9.,\-]", "", html.unescape(str(v)))
    if not re.search(r"\d", s):
        return None
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):   # 1.099,99
            s = s.replace(".", "").replace(",", ".")
        else:                              # 1,099.99
            s = s.replace(",", "")
    elif "," in s:
        head, _, tail = s.rpartition(",")
        s = f"{head.replace(',', '')}.{tail}" if len(tail) == 2 else s.replace(",", "")
    try:
        return Decimal(s).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except InvalidOperation:
        return None


def norm_currency(v):
    v = norm_text(v)
    if v is None:
        return None
    up = v.upper()
    if up in ISO_CODES:
        return up
    for sym in sorted(CURRENCY_SYMBOLS, key=len, reverse=True):
        if sym in v:
            return CURRENCY_SYMBOLS[sym]
    m = re.search(r"\b([A-Z]{3})\b", up)
    if m and m.group(1) in ISO_CODES:
        return m.group(1)
    return None


def norm_bool(v):
    if v is None:
        return None
    if isinstance(v, bool):
        return v
    s = norm_text(v)
    if s is None:
        return None
    s = s.casefold()
    if s in TRUE_WORDS or s.startswith("in stock"):
        return True
    if s in FALSE_WORDS or s.startswith("out of stock"):
        return False
    return None


def norm_rating(v):
    v = blank_to_none(v)
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = norm_text(v).casefold()
    if s in RATING_WORDS:
        return float(RATING_WORDS[s])
    m = re.match(r"^\s*(\d+(?:\.\d+)?)", s)
    if m:
        return float(m.group(1))
    for w, n in RATING_WORDS.items():
        if re.search(rf"\b{w}\b", s):
            return float(n)
    return None


def norm_url(v, base=None):
    v = norm_text(v)
    if v is None:
        return None
    u = urljoin(base, v) if base else v
    p = urlsplit(u)
    if not p.scheme or not p.netloc:
        return None
    host = p.hostname.lower() if p.hostname else ""
    if p.port and not ((p.scheme == "http" and p.port == 80) or (p.scheme == "https" and p.port == 443)):
        host = f"{host}:{p.port}"
    path = p.path or "/"
    trailing = path.endswith("/")
    path = posixpath.normpath(path)
    if trailing and not path.endswith("/"):
        path += "/"
    return urlunsplit((p.scheme.lower(), host, path, p.query, ""))


def normalise_field(field, value, base_url=None):
    if field == "title":
        return norm_text(value)
    if field == "category":
        return norm_category(value)
    if field == "price":
        return norm_price(value)
    if field == "currency":
        return norm_currency(value)
    if field == "in_stock":
        return norm_bool(value)
    if field == "rating":
        return norm_rating(value)
    if field in ("image_url", "product_url"):
        return norm_url(value, base_url)
    raise KeyError(field)


def exact_equal(pred, gold):
    """Strict comparison: same value as stored in the golden set, no cleaning."""
    if pred is None or gold is None:
        return pred is None and gold is None
    if isinstance(gold, bool) or isinstance(pred, bool):
        return pred is gold
    return str(pred) == str(gold)
