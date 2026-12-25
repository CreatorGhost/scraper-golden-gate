# scraper-golden-gate

A golden-dataset gate for AI-generated product scrapers. Before an LLM-written scraper may run, it is scored **per field** (title, price, currency, in_stock, rating, category, image_url, product_url) for **precision and recall** against 60 hand-verified product pages. Both exact and normalised matches are scored. The result is **PASS** or **BLOCK**, and every failing cell is shown as a gold-vs-scraper diff. A schema-drift test mutates the HTML and checks that the gate catches the regression.

Live page: `docs/index.html` (a single static file, no external assets, ready for GitHub Pages from `/docs`).

> Unofficial. Not affiliated with EDITED. Uses public scraping sandboxes only. Built on 2026-12-25.

## Measured results

All numbers below are produced by the scripts in this repo (`results/*.json`). They are not estimates. Golden set: 60 product pages, 30 from books.toscrape.com and 30 from webscraper.io/test-sites/e-commerce/static. Thresholds: every field needs normalised **precision ≥ 0.98** and **recall ≥ 0.95**, with zero crashes and a passed code review.

<!-- results:start -->
| scraper | model | gate | crash rate | failing cells | title | price | cur | stock | rating | cat | img | url |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `gemini_25_flash_lite_min` | gemini-2.5-flash-lite | **BLOCK** | 50% | 359/480 | 1.000 / 0.500 | 0.033 / 0.017 | 0.000 / 0.000 | 0.000 / 0.000 | n/a / 0.000 | 0.000 / 0.000 | n/a / 0.000 | 1.000 / 0.500 |
| `gemini_25_flash_min` | gemini-2.5-flash | **BLOCK** | 0% | 120/480 | 0.500 / 0.500 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | 0.000 / 0.000 | 0.508 / 0.500 | 1.000 / 1.000 |
| `gemini_25_pro_detailed` | gemini-2.5-pro | **PASS** | 0% | 0/480 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 |
| `gemini_35_flash_detailed` | gemini-3.5-flash | **BLOCK** | 100% | 420/480 | n/a / 0.000 | n/a / 0.000 | n/a / 0.000 | n/a / 0.000 | n/a / 0.000 | n/a / 0.000 | n/a / 0.000 | n/a / 0.000 |
| `gemini_35_flash_detailed_repair1` | gemini-3.5-flash | **BLOCK** | 0% | 30/480 | 0.500 / 0.500 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 |

Cells are normalised precision / recall per field. Exact-match numbers are in `results/summary.json`.

Schema-drift test (same 60 pages, mutated HTML, golden values unchanged):

| scraper | baseline | control_whitespace | renamed_classes | moved_price |
|---|---|---|---|---|
| `gemini_25_flash_lite_min` | BLOCK | BLOCK (+0 cells) | BLOCK (+1 cells) | BLOCK (+21 cells) |
| `gemini_25_flash_min` | BLOCK | BLOCK (+0 cells) | BLOCK (+30 cells) | BLOCK (+59 cells) |
| `gemini_25_pro_detailed` | PASS | PASS (+0 cells) | PASS (+0 cells) | BLOCK (+59 cells) |
| `gemini_35_flash_detailed_repair1` | BLOCK | BLOCK (+0 cells) | BLOCK (+0 cells) | BLOCK (+59 cells) |
<!-- results:end -->

What the gate caught (details and diffs on the page):

- `gemini_25_flash_min` and `gemini_35_flash_detailed_repair1` never crash, and price, currency and stock are perfect. Both still return sidebar-nav text (`HomeComputersPhones…` / `Home`) as the title on every webscraper.io page, because the nav also uses `itemprop="name"`.
- `gemini_25_flash_min` returns the thumbnail of a book from the "Products you recently viewed" strip as the image URL on 29 of 30 books pages.
- `gemini_35_flash_detailed` did not compile (a quote-escaping bug in its regexes). Static review rejected it and it never ran. One automated repair round fixed the syntax but not the title bug.
- Drift: the one PASS scraper survives whitespace changes and class renames. When the price block moves below the "recently viewed" strip, it does not crash. It returns the wrong price on books pages and no price on webscraper.io pages, and the gate flips it to BLOCK.

## How it works

1. **Fetch** (`scripts/fetch_pages.py`): fetches only the two practice sandboxes. It checks robots.txt (webscraper.io disallows `/test-sites/product/` and the pagination/scroll test sites, none of which are used; books.toscrape.com serves no robots.txt). One request every 1.5 s, cached to a directory you choose: 70 page requests in total, plus the two robots.txt files.
2. **Golden set** (`scripts/build_golden.py`, `ggate/reference.py`): each product is extracted in up to three independent ways: (A) the product page DOM, (B) the listing/category page it was linked from, (C) a regex pass / the "Product Information" table. A record is written only if every view agrees. Result: 480 field values, 420 seen by 2+ views, 0 disagreements (`golden/crosscheck.json`). Fields the page does not show are `null` (webscraper.io product pages show no stock and no category), so a scraper that guesses them is penalised for precision.
3. **Generate** (`scripts/generate_scrapers.py`): Gemini models write `scrape(html, url) -> dict` from two **held-out** pages that are not in the golden set. There are two prompts (`scrapers/prompts/`), minimal and detailed field-spec, plus one repair round that sends static-review findings back to the model. Transient 429/5xx responses are retried with exponential backoff, and calls are throttled.
4. **Review before run** (`ggate/review.py`, `scrapers/review_notes.json`): an AST check (import allow-list; no `eval/exec/open/__import__`; no dunder escapes), then a human read of every file. Review notes are pinned to the file's SHA-256, so regenerated code is not run until someone reviews it again.
5. **Run restricted** (`ggate/sandbox.py`, `ggate/harness.py`): runs in a `python3 -I` subprocess with an empty env and an empty temp cwd. Rlimits cap CPU and memory and block file writes and new processes. An audit hook blocks sockets, subprocesses, new imports and any file access outside the stdlib. Each page gets a 2 s alarm. Cached HTML arrives on stdin, and the scraper never sees the golden set.
6. **Score + gate** (`ggate/scorer.py`, `ggate/normalise.py`): per (page, field), a correct value is TP, a wrong value is FP+FN, a missing value is FN, and a value where gold is null is FP. Precision and recall are computed for exact and normalised match, overall and per site. Normalisation covers `£51.77` = `51.77` = `51.77` (float), `$` = `USD`, `Three` = `3`, whitespace/entities, and relative vs absolute URLs. Different values never match, e.g. 51.70 ≠ 51.77 and `’` ≠ `'`.
7. **Drift** (`ggate/drift.py`, `scripts/drift_test.py`): three mutations of the cached HTML that keep the product data unchanged. `control_whitespace` (must stay PASS), `renamed_classes` and `moved_price`.

## Run it

Python 3 standard library only, no pip installs (tested on Python 3.13).

```bash
CACHE=$(mktemp -d)                                         # raw HTML stays outside the repo
python3 -I scripts/fetch_pages.py   "$CACHE"               # ~2 min, 70 polite requests
python3 -I scripts/build_golden.py  "$CACHE"               # golden/golden.json + crosscheck.json
# optional, needs a Gemini key in a file; regenerated code must be re-reviewed (review_notes.json)
python3 -I scripts/generate_scrapers.py "$CACHE" --key-file /path/to/key
python3 -I scripts/run_gate.py      "$CACHE"               # results/<scraper>.json, summary.json
python3 -I scripts/drift_test.py    "$CACHE"               # results/drift.json
python3 -I scripts/build_site.py                           # docs/index.html + README table
python3 -I tests/test_normalise.py && python3 -I tests/test_scorer.py   # offline, 31 tests
```

Or `./run_all.sh` (everything except generation).

## Layout

```
ggate/        normalise.py, scorer.py (P/R + gate), review.py, sandbox.py, harness.py, drift.py, reference.py
scripts/      fetch_pages.py, build_golden.py, generate_scrapers.py, run_gate.py, drift_test.py, build_site.py
golden/       golden.json (60 records), crosscheck.json (per-field agreement of the 2-3 views)
scrapers/     5 Gemini-generated scrapers (verbatim), prompts/, review_notes.json
results/      summary.json, <scraper>.json (metrics + every failing diff), drift.json, review.json, generation.json
tests/        offline unit tests for the normaliser, scorer, gate, review, sandbox and mutations
docs/         index.html (GitHub Pages)
```

## Limits (honest)

- Two practice sandboxes with stable markup are far easier than real retailer sites: no JS rendering, variants, geo-pricing or anti-bot.
- In the golden set all books are in stock and no webscraper.io page shows stock, so `in_stock` = False is never exercised.
- The sandbox is defence in depth for code a human has already read. It is not a hardened jail (no seccomp/namespaces).
- LLM output is non-deterministic. Regenerating will produce different scrapers and different numbers. The committed `results/` match the committed `scrapers/`.
