# AI-GENERATED SCRAPER - do not edit by hand; regenerate instead.
# model: gemini-2.5-flash  prompt: scrapers/prompts/minimal.txt  generated: 2026-12-25
# Saved verbatim from the model reply (code block only). Reviewed before running: see results/review.json

import re
import html
from html.parser import HTMLParser
from urllib.parse import urljoin

class ProductHTMLParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_title = False
        self.in_price = False
        self.in_availability = False
        self.in_category = False
        self.in_ws_title = False
        self.in_ws_price = False
        self.in_ws_desc = False
        self.in_ws_review_count = False

        self.title_parts = []
        self.price_parts = []
        self.availability_parts = []
        self.category_parts = []
        
        self.ws_title_parts = []
        self.ws_price_parts = []
        self.ws_desc_parts = []
        self.ws_review_count_parts = []

        self.rating_classes = []
        self.ws_star_count = 0

        self.image_url = None
        self.raw_currency = None
        self.raw_price = None

    def handle_starttag(self, tag, attrs):
        attr_dict = dict(attrs)
        classes = attr_dict.get('class', '').split()
        itemprop = attr_dict.get('itemprop')

        # Sample 1: books.toscrape.com
        if tag == 'h1':
            self.in_title = True
        elif 'price_color' in classes:
            self.in_price = True
        elif 'availability' in classes and 'instock' in classes:
            self.in_availability = True
        elif tag == 'li' and 'active' in classes:
            # breadcrumb active item
            self.in_category = True
        elif tag == 'img' and ('thumbnail' in classes or 'carousel' in attr_dict.get('id', '')):
            if not self.image_url:
                self.image_url = attr_dict.get('src')
        elif 'star-rating' in classes:
            self.rating_classes.extend(classes)

        # Sample 2: webscraper.io
        if itemprop == 'name' and tag in ('h4', 'h1', 'span', 'div'):
            self.in_ws_title = True
        if itemprop == 'price' and tag in ('span', 'div'):
            self.in_ws_price = True
        if itemprop == 'description' and tag in ('p', 'div'):
            self.in_ws_desc = True
        if itemprop == 'reviewCount' and tag in ('span', 'div'):
            self.in_ws_review_count = True
        if itemprop == 'image' and tag == 'img':
            if not self.image_url:
                self.image_url = attr_dict.get('src')
        if 'ws-icon-star' in classes:
            self.ws_star_count += 1

    def handle_endtag(self, tag):
        if tag == 'h1':
            self.in_title = False
        if tag == 'p' or tag == 'span':
            self.in_price = False
            self.in_availability = False
        if tag == 'li':
            self.in_category = False
        if self.in_ws_title and tag in ('h4', 'h1', 'span', 'div'):
            self.in_ws_title = False
        if self.in_ws_price and tag in ('span', 'div'):
            self.in_ws_price = False
        if self.in_ws_desc and tag in ('p', 'div'):
            self.in_ws_desc = False
        if self.in_ws_review_count and tag in ('span', 'div'):
            self.in_ws_review_count = False

    def handle_data(self, data):
        if self.in_title:
            self.title_parts.append(data)
        if self.in_price:
            self.price_parts.append(data)
        if self.in_availability:
            self.availability_parts.append(data)
        if self.in_category:
            self.category_parts.append(data)
        if self.in_ws_title:
            self.ws_title_parts.append(data)
        if self.in_ws_price:
            self.ws_price_parts.append(data)
        if self.in_ws_desc:
            self.ws_desc_parts.append(data)
        if self.in_ws_review_count:
            self.ws_review_count_parts.append(data)


def scrape(html_content: str, url: str) -> dict:
    parser = ProductHTMLParser()
    parser.feed(html_content)

    # 1. Title
    title = None
    ws_title = "".join(parser.ws_title_parts).strip()
    bs_title = "".join(parser.title_parts).strip()
    if ws_title:
        title = ws_title
    elif bs_title:
        title = bs_title

    # 2. Price and Currency
    price = None
    currency = None
    
    raw_price_str = "".join(parser.price_parts).strip()
    ws_price_str = "".join(parser.ws_price_parts).strip()

    if ws_price_str:
        # e.g., "$295.99"
        match = re.search(r'([^\d\s\.,]+)?\s*([\d,\.]+)', ws_price_str)
        if match:
            curr_symbol, num_str = match.groups()
            try:
                price = float(num_str.replace(',', ''))
            except ValueError:
                pass
            if curr_symbol:
                if curr_symbol == '$':
                    currency = 'USD'
                elif curr_symbol == '£':
                    currency = 'GBP'
                elif curr_symbol == '€':
                    currency = 'EUR'
                else:
                    currency = curr_symbol
    elif raw_price_str:
        # e.g., "£47.82"
        match = re.search(r'([^\d\s\.,]+)?\s*([\d,\.]+)', raw_price_str)
        if match:
            curr_symbol, num_str = match.groups()
            try:
                price = float(num_str.replace(',', ''))
            except ValueError:
                pass
            if curr_symbol:
                if curr_symbol == '£':
                    currency = 'GBP'
                elif curr_symbol == '$':
                    currency = 'USD'
                elif curr_symbol == '€':
                    currency = 'EUR'
                else:
                    currency = curr_symbol

    # Fallback currency search in whole HTML if not found
    if not currency:
        if '£' in html_content:
            currency = 'GBP'
        elif '$' in html_content:
            currency = 'USD'
        elif '€' in html_content:
            currency = 'EUR'

    # 3. In Stock
    in_stock = None
    avail_text = "".join(parser.availability_parts).lower()
    if 'in stock' in avail_text:
        in_stock = True
    elif 'out of stock' in avail_text:
        in_stock = False
    else:
        # Check standard webscraper patterns or general presence
        if 'instock' in html_content.lower() or 'in-stock' in html_content.lower():
            # If explicit availability text isn't parsed, but class exists
            pass

    # Webscraper.io usually doesn't have an explicit out-of-stock badge unless specified, 
    # but let's check standard selectors if needed. For books.toscrape, it's parsed.
    if in_stock is None:
        if 'in stock' in html_content.lower():
            in_stock = True

    # 4. Rating
    rating = None
    word_to_num = {
        'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5,
        '1': 1, '2': 2, '3': 3, '4': 4, '5': 5
    }
    for cls in parser.rating_classes:
        cls_lower = cls.lower()
        if cls_lower in word_to_num:
            rating = float(word_to_num[cls_lower])
            break

    if rating is None and parser.ws_star_count > 0:
        rating = float(parser.ws_star_count)

    # 5. Category
    category = None
    cat_text = "".join(parser.category_parts).strip()
    if cat_text:
        category = cat_text
    else:
        # Try finding breadcrumbs or meta tags
        breadcrumbs = re.findall(r'<li[^>]*>\s*<a[^>]*>(.*?)</a>\s*</li>', html_content, re.DOTALL)
        if breadcrumbs:
            # Filter out 'Home'
            clean_crumbs = [re.sub(r'<[^>]+>', '', b).strip() for b in breadcrumbs]
            clean_crumbs = [c for c in clean_crumbs if c.lower() and c.lower() != 'home']
            if clean_crumbs:
                category = clean_crumbs[-1]

    # 6. Image URL
    image_url = None
    if parser.image_url:
        image_url = urljoin(url, parser.image_url)

    # 7. Product URL
    product_url = url

    return {
        "title": title,
        "price": price,
        "currency": currency,
        "in_stock": in_stock,
        "rating": rating,
        "category": category,
        "image_url": image_url,
        "product_url": product_url
    }
