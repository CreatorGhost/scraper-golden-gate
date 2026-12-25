import sys
import unittest
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ggate.normalise import (exact_equal, norm_bool, norm_category, norm_currency, norm_price,  # noqa: E402
                             norm_rating, norm_text, norm_url)


class TestPrice(unittest.TestCase):
    def test_formats_that_mean_the_same_price(self):
        for v in ["51.77", "£51.77", " £ 51.77 ", 51.77, "51.770", "GBP 51.77", "51,77 €", Decimal("51.77")]:
            self.assertEqual(norm_price(v), Decimal("51.77"), v)

    def test_thousands_separators(self):
        self.assertEqual(norm_price("$1,099.99"), Decimal("1099.99"))
        self.assertEqual(norm_price("1.099,99 €"), Decimal("1099.99"))
        self.assertEqual(norm_price("1,099"), Decimal("1099.00"))

    def test_different_prices_stay_different(self):
        self.assertNotEqual(norm_price("51.70"), norm_price("51.77"))
        self.assertNotEqual(norm_price(51.7), norm_price("51.77"))

    def test_garbage(self):
        for v in [None, "", "   ", "N/A", "£", True]:
            self.assertIsNone(norm_price(v), v)


class TestCurrency(unittest.TestCase):
    def test_symbols_and_codes(self):
        self.assertEqual(norm_currency("£"), "GBP")
        self.assertEqual(norm_currency("$"), "USD")
        self.assertEqual(norm_currency("usd"), "USD")
        self.assertEqual(norm_currency("£51.77"), "GBP")
        self.assertEqual(norm_currency(" EUR "), "EUR")

    def test_unknown(self):
        self.assertIsNone(norm_currency("dollars"))
        self.assertIsNone(norm_currency(None))
        self.assertIsNone(norm_currency("Â"))  # mojibake fragment is not a currency


class TestText(unittest.TestCase):
    def test_whitespace_and_entities(self):
        self.assertEqual(norm_text("  It&#39;s Only\n   the  Himalayas "), "It's Only the Himalayas")
        self.assertEqual(norm_text("A &amp; B"), "A & B")
        self.assertIsNone(norm_text("   "))

    def test_curly_quotes_are_content(self):
        self.assertNotEqual(norm_text("Noah’s Ark"), norm_text("Noah's Ark"))

    def test_category_casefold(self):
        self.assertEqual(norm_category(" Travel "), norm_category("travel"))


class TestBoolRating(unittest.TestCase):
    def test_in_stock(self):
        self.assertTrue(norm_bool("In stock (22 available)"))
        self.assertTrue(norm_bool("http://schema.org/InStock"))
        self.assertFalse(norm_bool("Out of stock"))
        self.assertFalse(norm_bool(False))
        self.assertIsNone(norm_bool("maybe"))

    def test_rating(self):
        for v in [3, 3.0, "3", "Three", "three stars", "3/5", "star-rating Three"]:
            self.assertEqual(norm_rating(v), 3.0, v)
        self.assertIsNone(norm_rating(None))
        self.assertIsNone(norm_rating(True))


class TestUrl(unittest.TestCase):
    BASE = "https://books.toscrape.com/catalogue/x_1/index.html"

    def test_relative_resolves(self):
        self.assertEqual(norm_url("../../media/cache/a.jpg", self.BASE), "https://books.toscrape.com/media/cache/a.jpg")

    def test_host_case_fragment_port(self):
        self.assertEqual(norm_url("HTTPS://Books.ToScrape.com:443/a/./b/../c#top"), "https://books.toscrape.com/a/c")

    def test_trailing_slash_kept(self):
        self.assertEqual(norm_url("https://x.org/a/"), "https://x.org/a/")

    def test_relative_without_base_is_invalid(self):
        self.assertIsNone(norm_url("/images/a.png"))


class TestExact(unittest.TestCase):
    def test_exact_is_strict(self):
        self.assertTrue(exact_equal("51.77", "51.77"))
        self.assertFalse(exact_equal("£51.77", "51.77"))
        self.assertFalse(exact_equal(3.0, 3))
        self.assertFalse(exact_equal(1, True))
        self.assertTrue(exact_equal(None, None))


if __name__ == "__main__":
    unittest.main()
