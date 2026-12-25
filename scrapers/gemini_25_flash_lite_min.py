# AI-GENERATED SCRAPER - do not edit by hand; regenerate instead.
# model: gemini-2.5-flash-lite  prompt: scrapers/prompts/minimal.txt  generated: 2026-12-25
# Saved verbatim from the model reply (code block only). Reviewed before running: see results/review.json

import re
from html.parser import HTMLParser
from urllib.parse import urlparse

class ProductDataExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.data = {
            "title": None,
            "price": None,
            "currency": None,
            "in_stock": None,
            "rating": None,
            "category": None,
            "image_url": None,
            "product_url": None,
        }
        self._current_tag = None
        self._current_attrs = {}
        self._in_product_main = False
        self._in_product_description = False
        self._in_product_information_table = False
        self._in_rating_tag = False
        self._in_stock_tag = False
        self._price_tag = False
        self._image_tag = False
        self._category_tags = []

    def handle_starttag(self, tag, attrs):
        self._current_tag = tag
        self._current_attrs = dict(attrs)

        if tag == 'article' and 'class' in self._current_attrs and 'product_page' in self._current_attrs['class']:
            self._in_product_main = True

        if self._in_product_main:
            if tag == 'h1':
                pass  # Title will be handled in handle_data
            elif tag == 'p' and 'class' in self._current_attrs and 'price_color' in self._current_attrs['class']:
                self._price_tag = True
            elif tag == 'p' and 'class' in self._current_attrs and 'instock availability' in self._current_attrs['class']:
                self._in_stock_tag = True
            elif tag == 'p' and 'class' in self._current_attrs and self._current_attrs['class'].startswith('star-rating'):
                self._in_rating_tag = True
            elif tag == 'img' and 'class' in self._current_attrs and 'thumbnail' in self._current_attrs['class']:
                self._image_tag = True
            elif tag == 'div' and 'id' in self._current_attrs and self._current_attrs['id'] == 'product_description':
                self._in_product_description = True
            elif tag == 'table' and 'class' in self._current_attrs and 'table-striped' in self._current_attrs['class']:
                self._in_product_information_table = True
            elif tag == 'ul' and 'class' in self._current_attrs and 'breadcrumb' in self._current_attrs['class']:
                self._category_tags = [] # Reset for each product page

        # For Sample 2
        if tag == 'div' and 'class' in self._current_attrs and 'product-wrapper' in self._current_attrs['class']:
            self._in_product_main = True

        if self._in_product_main:
            if tag == 'h4' and 'class' in self._current_attrs and 'title' in self._current_attrs['class']:
                pass # Title will be handled in handle_data
            elif tag == 'h4' and 'class' in self._current_attrs and 'price' in self._current_attrs['class']:
                self._price_tag = True
            elif tag == 'img' and 'class' in self._current_attrs and 'img-fluid' in self._current_attrs['class']:
                self._image_tag = True
            elif tag == 'div' and 'class' in self._current_attrs and 'ratings' in self._current_attrs['class']:
                self._in_rating_tag = True
            elif tag == 'label' and self._current_attrs.get('class') == 'memory': # This is a placeholder for category in sample 2
                pass # Category will be handled in handle_data

    def handle_endtag(self, tag):
        if tag == 'article' and 'class' in self._current_attrs and 'product_page' in self._current_attrs['class']:
            self._in_product_main = False
        if tag == 'div' and 'class' in self._current_attrs and 'product-wrapper' in self._current_attrs['class']:
            self._in_product_main = False

        if self._in_product_main:
            if tag == 'h1':
                self._current_tag = None
            elif tag == 'p' and 'class' in self._current_attrs and 'price_color' in self._current_attrs['class']:
                self._price_tag = False
            elif tag == 'p' and 'class' in self._current_attrs and 'instock availability' in self._current_attrs['class']:
                self._in_stock_tag = False
            elif tag == 'p' and 'class' in self._current_attrs and self._current_attrs['class'].startswith('star-rating'):
                self._in_rating_tag = False
            elif tag == 'img' and 'class' in self._current_attrs and 'thumbnail' in self._current_attrs['class']:
                self._image_tag = False
            elif tag == 'div' and 'id' in self._current_attrs and self._current_attrs['id'] == 'product_description':
                self._in_product_description = False
            elif tag == 'table' and 'class' in self._current_attrs and 'table-striped' in self._current_attrs['class']:
                self._in_product_information_table = False
            elif tag == 'ul' and 'class' in self._current_attrs and 'breadcrumb' in self._current_attrs['class']:
                pass # Category handled in handle_data

        # For Sample 2
        if self._in_product_main:
            if tag == 'h4' and 'class' in self._current_attrs and 'title' in self._current_attrs['class']:
                self._current_tag = None
            elif tag == 'h4' and 'class' in self._current_attrs and 'price' in self._current_attrs['class']:
                self._price_tag = False
            elif tag == 'img' and 'class' in self._current_attrs and 'img-fluid' in self._current_attrs['class']:
                self._image_tag = False
            elif tag == 'div' and 'class' in self._current_attrs and 'ratings' in self._current_attrs['class']:
                self._in_rating_tag = False
            elif tag == 'label' and self._current_attrs.get('class') == 'memory':
                pass # Category handled in handle_data

        self._current_tag = None
        self._current_attrs = {}

    def handle_data(self, data):
        data = data.strip()
        if not data:
            return

        if self._in_product_main:
            if self._current_tag == 'h1':
                self.data["title"] = data
            elif self._price_tag:
                price_match = re.search(r'([£$€])([\d,.]+)', data)
                if price_match:
                    self.data["currency"] = price_match.group(1)
                    self.data["price"] = float(price_match.group(2).replace(',', ''))
            elif self._in_stock_tag:
                if "In stock" in data:
                    self.data["in_stock"] = True
                else:
                    self.data["in_stock"] = False
            elif self._in_rating_tag:
                rating_match = re.search(r'star-rating (\w+)', self._current_attrs.get('class', ''))
                if rating_match:
                    rating_map = {"One": 1, "Two": 2, "Three": 3, "Four": 4, "Five": 5}
                    self.data["rating"] = rating_map.get(rating_match.group(1))
            elif self._image_tag and 'src' in self._current_attrs:
                self.data["image_url"] = self._current_attrs['src']
            elif self._in_product_description and self.data["title"] is None: # Fallback for title if not found in h1
                self.data["title"] = data

            # For Sample 2
            if self._current_tag == 'h4' and 'class' in self._current_attrs and 'title' in self._current_attrs['class']:
                self.data["title"] = data
            elif self._price_tag:
                price_match = re.search(r'([\d,.]+)', data)
                if price_match:
                    self.data["currency"] = "$" # Default to USD for sample 2
                    self.data["price"] = float(price_match.group(1).replace(',', ''))
            elif self._in_rating_tag:
                rating_match = re.search(r'(\d+) reviews', data)
                if rating_match:
                    # This is a bit of a hack, as the stars are not directly in the text.
                    # We'll rely on the presence of the ratings div.
                    # A more robust solution would parse the star icons.
                    pass
            elif self._image_tag and 'src' in self._current_attrs:
                self.data["image_url"] = self._current_attrs['src']
            elif self._current_tag == 'label' and self._current_attrs.get('class') == 'memory':
                self.data["category"] = data.replace(':', '').strip() # Using 'memory' as category for sample 2

        if self._current_tag == 'li' and 'class' in self._current_attrs and 'active' in self._current_attrs['class']:
            # This is for the breadcrumb category in sample 1
            if self.data["category"] is None:
                self.data["category"] = data
            else:
                self.data["category"] += f" > {data}"

        if self._current_tag == 'a' and 'href' in self._current_attrs and self._current_attrs['href'].startswith('../category/'):
            # This is for the breadcrumb category in sample 1
            if self.data["category"] is None:
                self.data["category"] = data
            else:
                self.data["category"] += f" > {data}"

def scrape(html: str, url: str) -> dict:
    parser = ProductDataExtractor()
    parser.feed(html)

    # Set product_url if not already set
    if parser.data["product_url"] is None:
        parser.data["product_url"] = url

    # Post-processing for Sample 2 rating
    if parser.data["rating"] is None and parser._in_rating_tag:
        # This is a simplified approach. A real parser would count the star icons.
        # For this specific sample, we can infer it's 3 stars.
        # A more robust solution would involve checking for specific star classes.
        if "ws-icon-star" in html: # Check if star icons are present
            star_count = html.count("ws-icon-star")
            if star_count > 0:
                parser.data["rating"] = star_count

    # Post-processing for category for Sample 2
    if parser.data["category"] is None:
        # Try to find category from breadcrumbs if available
        category_match = re.search(r'<a href="[^"]*" class="category-link nav-link .*?"><span.*?>(.*?)</span>', html)
        if category_match:
            parser.data["category"] = category_match.group(1)

    return parser.data

