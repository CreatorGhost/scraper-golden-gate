"""Review, run and score every scraper in scrapers/ against the golden set.

Usage:  python3 -I scripts/run_gate.py CACHE_DIR

Writes results/<scraper>.json (metrics + every failing diff), results/review.json
and results/summary.json. Code that fails static review is never executed.
"""
import hashlib
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from ggate.review import review_source  # noqa: E402
from ggate.sandbox import run_scraper  # noqa: E402
from ggate.scorer import DEFAULT_THRESHOLDS, gate, score  # noqa: E402


def load_pages(cache, golden):
    man = json.loads((cache / "manifest.json").read_text())
    return [{"id": g["id"], "url": g["url"], "html": (cache / man[g["url"]]["file"]).read_text(encoding="utf-8")}
            for g in golden]


def evaluate(path, golden, pages, human_notes):
    src = path.read_text()
    sha = hashlib.sha256(src.encode()).hexdigest()
    findings = review_source(src)
    note = human_notes.get(path.stem, {})
    human_ok = note.get("sha256") == sha and note.get("verdict") == "ok-to-run"
    review = {"static_findings": findings, "human_review": note.get("notes"),
              "human_reviewed_this_exact_code": note.get("sha256") == sha, "ok_to_run": not findings and human_ok}
    if review["ok_to_run"]:
        t0 = time.time()
        preds = run_scraper(path, pages)
        review["run_seconds"] = round(time.time() - t0, 2)
    else:
        preds = {p["id"]: {"output": None, "error": "not run: review failed"} for p in pages}
    res = score(golden, preds)
    verdict, reasons = gate(res, DEFAULT_THRESHOLDS, review_ok=review["ok_to_run"])
    return dict(scraper=path.stem, code_sha256=sha, verdict=verdict, reasons=reasons, review=review, **res), preds


def main(cache_dir):
    cache = Path(cache_dir)
    golden = json.loads((ROOT / "golden" / "golden.json").read_text())
    pages = load_pages(cache, golden)
    human_notes = json.loads((ROOT / "scrapers" / "review_notes.json").read_text())
    summary = {"thresholds": DEFAULT_THRESHOLDS, "golden_pages": len(golden), "scrapers": []}
    reviews = {}
    for path in sorted((ROOT / "scrapers").glob("*.py")):
        res, _ = evaluate(path, golden, pages, human_notes)
        (ROOT / "results" / f"{path.stem}.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
        reviews[path.stem] = res["review"]
        summary["scrapers"].append({
            "scraper": path.stem, "verdict": res["verdict"], "reasons": res["reasons"],
            "error_rate": res["error_rate"], "failing_cells": len(res["diffs"]),
            "fields": {f: {"exact": {k: m["exact"][k] for k in ("precision", "recall")},
                           "normalised": {k: m["normalised"][k] for k in ("precision", "recall")}}
                       for f, m in res["fields"].items()},
        })
        print(f"{path.stem:32s} {res['verdict']:5s} errors={res['error_rate']:.0%} failing_cells={len(res['diffs'])}")
    summary["generated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    (ROOT / "results" / "review.json").write_text(json.dumps(reviews, indent=1))
    (ROOT / "results" / "summary.json").write_text(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
