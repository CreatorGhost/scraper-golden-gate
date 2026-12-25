"""Schema-drift regression test: mutate the cached HTML and re-run the gate.

Usage:  python3 -I scripts/drift_test.py CACHE_DIR

For every scraper that passed static review, runs each mutation in
ggate/drift.py over all 60 golden pages and compares against the unmutated
baseline. Writes results/drift.json.
"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from ggate.drift import MUTATIONS  # noqa: E402
from ggate.review import review_source  # noqa: E402
from ggate.sandbox import run_scraper  # noqa: E402
from ggate.scorer import DEFAULT_THRESHOLDS, gate, score  # noqa: E402
from run_gate import load_pages  # noqa: E402  (same folder)


def field_regressions(base, cur):
    out = []
    for f, m in cur["fields"].items():
        b, c = base["fields"][f]["normalised"], m["normalised"]
        for k in ("precision", "recall"):
            if b[k] is not None and (c[k] is None or c[k] < b[k]):
                out.append({"field": f, "metric": k, "before": b[k], "after": c[k]})
    return out


def main(cache_dir):
    cache = Path(cache_dir)
    golden = json.loads((ROOT / "golden" / "golden.json").read_text())
    site_of = {g["id"]: g["site"] for g in golden}
    pages = load_pages(cache, golden)
    report = {"mutations": {k: (v.__doc__ or "").strip() for k, v in MUTATIONS.items()}, "scrapers": {}}
    for path in sorted((ROOT / "scrapers").glob("*.py")):
        if review_source(path.read_text()):
            continue
        base = score(golden, run_scraper(path, pages))
        bv, _ = gate(base, DEFAULT_THRESHOLDS)
        entry = {"baseline": bv, "runs": {}}
        for name, fn in MUTATIONS.items():
            mutated = [dict(p, html=fn(p["html"], site_of[p["id"]])) for p in pages]
            res = score(golden, run_scraper(path, mutated))
            verdict, reasons = gate(res, DEFAULT_THRESHOLDS)
            regs = field_regressions(base, res)
            base_keys = {(d["id"], d["field"]) for d in base["diffs"]}
            new_diffs = [d for d in res["diffs"] if (d["id"], d["field"]) not in base_keys]
            entry["runs"][name] = {"verdict": verdict, "reasons": reasons, "regressions": regs,
                                   "error_rate": res["error_rate"], "new_failing_cells": len(new_diffs),
                                   "new_diffs_sample": [d for site in ("books", "webscraper")
                                                        for d in [x for x in new_diffs if x["site"] == site][:6]],
                                   "fields": {f: m["normalised"] for f, m in res["fields"].items()}}
            print(f"{path.stem:32s} baseline={bv:5s} {name:20s} -> {verdict:5s} new_failing_cells={len(new_diffs)}")
        report["scrapers"][path.stem] = entry
    report["generated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    (ROOT / "results" / "drift.json").write_text(json.dumps(report, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[1])
