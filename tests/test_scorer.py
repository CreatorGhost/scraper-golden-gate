import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from ggate.drift import MUTATIONS  # noqa: E402
from ggate.review import review_source  # noqa: E402
from ggate.sandbox import run_scraper  # noqa: E402
from ggate.scorer import DEFAULT_THRESHOLDS, gate, score  # noqa: E402

URL = "https://books.toscrape.com/catalogue/x_1/index.html"


def gold(i, **over):
    f = {"title": f"Book {i}", "price": "10.00", "currency": "GBP", "in_stock": True, "rating": 3,
         "category": "Travel", "image_url": "https://books.toscrape.com/media/a.jpg", "product_url": URL}
    f.update(over)
    return {"id": f"p{i}", "site": "books", "url": URL, "fields": f}


def perfect(g):
    return {g["id"]: {"output": dict(g["fields"]), "error": None}}


class TestCounting(unittest.TestCase):
    def test_perfect_scraper_passes(self):
        G = [gold(i) for i in range(10)]
        preds = {}
        for g in G:
            preds.update(perfect(g))
        r = score(G, preds)
        self.assertEqual(r["fields"]["price"]["exact"]["precision"], 1.0)
        self.assertEqual(r["diffs"], [])
        self.assertEqual(gate(r)[0], "PASS")

    def test_wrong_value_is_fp_and_fn(self):
        G = [gold(0), gold(1)]
        preds = {**perfect(G[0]), "p1": {"output": dict(G[1]["fields"], price="99.00"), "error": None}}
        m = score(G, preds)["fields"]["price"]["normalised"]
        self.assertEqual((m["tp"], m["fp"], m["fn"]), (1, 1, 1))
        self.assertEqual((m["precision"], m["recall"]), (0.5, 0.5))

    def test_missing_hurts_recall_only(self):
        G = [gold(0), gold(1)]
        preds = {**perfect(G[0]), "p1": {"output": dict(G[1]["fields"], rating=None), "error": None}}
        m = score(G, preds)["fields"]["rating"]["normalised"]
        self.assertEqual((m["precision"], m["recall"]), (1.0, 0.5))

    def test_spurious_value_hurts_precision_only(self):
        G = [gold(0), gold(1, category=None)]
        preds = {**perfect(G[0]), "p1": {"output": dict(G[1]["fields"], category="Home"), "error": None}}
        r = score(G, preds)
        m = r["fields"]["category"]["normalised"]
        self.assertEqual((m["precision"], m["recall"]), (0.5, 1.0))
        self.assertEqual(r["diffs"][0]["kind"], "spurious")

    def test_absent_and_not_predicted_is_neutral(self):
        G = [gold(0, in_stock=None)]
        r = score(G, perfect(G[0]))
        self.assertIsNone(r["fields"]["in_stock"]["normalised"]["precision"])
        self.assertEqual(gate(r)[0], "PASS")

    def test_exact_vs_normalised(self):
        G = [gold(0)]
        preds = {"p0": {"output": dict(G[0]["fields"], price="£10", rating=3.0, title="  Book 0 "), "error": None}}
        r = score(G, preds)
        for f in ("price", "rating", "title"):
            self.assertEqual(r["fields"][f]["exact"]["recall"], 0.0, f)
            self.assertEqual(r["fields"][f]["normalised"]["recall"], 1.0, f)
        self.assertEqual(r["diffs"], [])  # normalised matches are not failures
        self.assertEqual(gate(r)[0], "PASS")

    def test_empty_string_counts_as_missing(self):
        G = [gold(0)]
        preds = {"p0": {"output": dict(G[0]["fields"], title=""), "error": None}}
        self.assertEqual(score(G, preds)["diffs"][0]["kind"], "missing")


class TestGate(unittest.TestCase):
    def test_thresholds(self):
        G = [gold(i) for i in range(50)]
        preds = {}
        for g in G:
            preds.update(perfect(g))
        preds["p0"]["output"]["price"] = None            # recall 49/50 = 0.98 >= 0.95
        self.assertEqual(gate(score(G, preds))[0], "PASS")
        for i in range(1, 3):                            # 2 wrong + 1 missing: precision 47/49 = 0.959 < 0.98
            preds[f"p{i}"]["output"]["price"] = "1.00"
        verdict, reasons = gate(score(G, preds))
        self.assertEqual(verdict, "BLOCK")
        self.assertTrue(any(r.startswith("price: precision") for r in reasons))

    def test_any_crash_blocks(self):
        G = [gold(i) for i in range(3)]
        preds = {**perfect(G[0]), **perfect(G[1]), "p2": {"output": None, "error": "ValueError"}}
        verdict, reasons = gate(score(G, preds))
        self.assertEqual(verdict, "BLOCK")
        self.assertIn("error_rate", reasons[0])

    def test_failed_review_blocks(self):
        G = [gold(0)]
        self.assertEqual(gate(score(G, perfect(G[0])), DEFAULT_THRESHOLDS, review_ok=False)[0], "BLOCK")


class TestReviewAndSandbox(unittest.TestCase):
    def test_static_review(self):
        self.assertEqual(review_source("import re\ndef scrape(html, url):\n    return {}\n"), [])
        bad = review_source("import socket\nimport os\ndef scrape(h, u):\n    return eval('1')\n")
        self.assertEqual(len(bad), 3)
        self.assertTrue(review_source("def f():\n  pass\n"))           # no scrape()
        self.assertTrue(review_source("def scrape(h, u):\n  x = '\n"))  # syntax error

    def test_sandbox_blocks_network_files_and_loops(self):
        import tempfile
        src = (
            "def scrape(html, url):\n"
            "    if url == 'net':\n        import socket\n        socket.create_connection(('example.com', 80))\n"
            "    if url == 'write':\n        open('x.txt', 'w').write('x')\n"
            "    if url == 'read':\n        return {'t': open('/etc/hostname').read()}\n"
            "    if url == 'loop':\n        while True: pass\n"
            "    import re\n    return {'title': re.search('<h1>(.*)</h1>', html).group(1)}\n")
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "s.py"
            p.write_text(src)
            pages = [{"id": k, "url": k, "html": "<h1>Hi</h1>"} for k in ("net", "write", "read", "loop", "ok")]
            res = run_scraper(p, pages, timeout=30)
        self.assertIn("PermissionError", res["net"]["error"])
        self.assertIn("PermissionError", res["write"]["error"])
        self.assertIn("PermissionError", res["read"]["error"])
        self.assertIn("PageTimeout", res["loop"]["error"])
        self.assertEqual(res["ok"]["output"], {"title": "Hi"})


class TestDriftMutations(unittest.TestCase):
    BOOKS = ('<body><div class="col-sm-6 product_main"><h1>T</h1><p class="price_color">£1.00</p></div>'
             '<h2>Products you recently viewed</h2><p class="price_color">£9.99</p></body>')

    def test_moved_price_puts_main_price_after_recommendations(self):
        out = MUTATIONS["moved_price"](self.BOOKS, "books")
        self.assertLess(out.index("£9.99"), out.index("£1.00"))
        self.assertIn('class="buy-bar"', out)

    def test_rename(self):
        out = MUTATIONS["renamed_classes"](self.BOOKS, "books")
        self.assertNotIn("price_color", out)

    def test_mutation_must_apply(self):
        with self.assertRaises(AssertionError):
            MUTATIONS["renamed_classes"]("<html></html>", "webscraper")


if __name__ == "__main__":
    unittest.main()
