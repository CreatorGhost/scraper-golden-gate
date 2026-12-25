"""Build golden/golden.json from the cached sandbox pages, cross-checking every field.

Usage:  python3 -I scripts/build_golden.py CACHE_DIR

A product only enters the golden set if all views that can see a field agree
(see ggate/reference.py). Disagreements are written to golden/crosscheck.json
and abort the build.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from ggate import reference as ref  # noqa: E402
from ggate.normalise import FIELDS  # noqa: E402


def load(cache, url):
    man = json.loads((cache / "manifest.json").read_text())
    return (cache / man[url]["file"]).read_text(encoding="utf-8")


def main(cache_dir):
    cache = Path(cache_dir)
    plan = json.loads((cache / "plan.json").read_text())
    listing_view = {}
    for l in plan["listings"]:
        fn = ref.books_listing_B if l["site"] == "books" else ref.ws_listing_B
        for purl, rec in fn(load(cache, l["url"]), l["url"]).items():
            listing_view[purl] = dict(rec, _listing=l["url"])
    golden, checks, problems = [], [], []
    for purl in plan["products"]:
        site = "books" if "toscrape" in purl else "webscraper"
        html = load(cache, purl)
        A = (ref.books_product_A if site == "books" else ref.ws_product_A)(html, purl)
        C = (ref.books_product_C if site == "books" else ref.ws_product_C)(html, purl)
        B = listing_view[purl]
        per_field = {}
        for f in FIELDS:
            views = {"A_product_dom": A.get(f)}
            if f in B:
                views["B_listing_page"] = B[f]
            if f in C:
                views["C_product_regex"] = C[f]
            vals = {json.dumps(v) for v in views.values()}
            agree = len(vals) == 1
            per_field[f] = {"views": list(views), "agree": agree}
            if not agree:
                problems.append({"url": purl, "field": f, "views": views})
        slug = purl.rstrip("/").split("/")[-2] if site == "books" else "product-" + purl.rsplit("/", 1)[-1]
        rec = {"id": f"{site}:{slug}", "site": site, "url": purl, "fields": {f: A[f] for f in FIELDS},
               "found_on": B["_listing"]}
        if site == "webscraper":
            rec["listing_category_not_on_product_page"] = B["listing_category"]
        golden.append(rec)
        checks.append({"id": rec["id"], "fields": per_field})
    out = ROOT / "golden"
    out.mkdir(exist_ok=True)
    summary = {
        "products": len(golden),
        "by_site": {s: sum(1 for g in golden if g["site"] == s) for s in ("books", "webscraper")},
        "field_checks": sum(len(c["fields"]) for c in checks),
        "field_checks_with_2plus_views": sum(1 for c in checks for v in c["fields"].values() if len(v["views"]) >= 2),
        "disagreements": problems,
    }
    (out / "crosscheck.json").write_text(json.dumps({"summary": summary, "checks": checks}, indent=1, ensure_ascii=False))
    if problems:
        print(json.dumps(problems[:10], indent=1, ensure_ascii=False))
        sys.exit(f"{len(problems)} disagreements; golden set NOT written")
    (out / "golden.json").write_text(json.dumps(golden, indent=1, ensure_ascii=False))
    print(json.dumps({k: v for k, v in summary.items() if k != "disagreements"}))


if __name__ == "__main__":
    main(sys.argv[1])
