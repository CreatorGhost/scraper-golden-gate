"""Per-field precision / recall against a golden dataset, plus the PASS/BLOCK gate.

Counting rule, per (page, field):
  * the scraper returned a value and it matches gold        -> TP
  * the scraper returned a value that does not match gold
    (wrong value, or gold says the field is absent)          -> FP
  * gold has a value and the scraper missed it or got it
    wrong                                                    -> FN
A wrong value is therefore both an FP and an FN (standard for extraction).
Empty strings count as "no value". Pages where the scraper crashed count as
"no value" for every field and are also counted in error_rate.
"""
from .normalise import FIELDS, blank_to_none, exact_equal, normalise_field

DEFAULT_THRESHOLDS = {
    "min_precision": 0.98,   # per field, normalised match
    "min_recall": 0.95,      # per field, normalised match
    "max_error_rate": 0.0,   # share of pages where the scraper raised / timed out
}


def _ratio(num, den):
    return None if den == 0 else round(num / den, 4)


def compare(field, pred, gold, base_url):
    pred = blank_to_none(pred)
    exact = exact_equal(pred, gold)
    if pred is None or gold is None:
        norm = pred is None and gold is None
    else:
        np_, ng = normalise_field(field, pred, base_url), normalise_field(field, gold, base_url)
        norm = np_ is not None and np_ == ng
    return exact, norm


def score(golden, predictions, fields=FIELDS):
    """golden: list of {id, site, url, fields:{...}}; predictions: {id: {"output": dict|None, "error": str|None}}."""
    counts = {f: {m: {"tp": 0, "fp": 0, "fn": 0} for m in ("exact", "normalised")} for f in fields}
    by_site = {}
    diffs = []
    errors = []
    for rec in golden:
        pid, url, site = rec["id"], rec["url"], rec["site"]
        res = predictions.get(pid) or {"output": None, "error": "no result"}
        out = res.get("output") or {}
        if res.get("error"):
            errors.append({"id": pid, "url": url, "error": res["error"]})
        if not isinstance(out, dict):
            out = {}
        site_counts = by_site.setdefault(site, {f: {"tp": 0, "fp": 0, "fn": 0} for f in fields})
        for f in fields:
            gold = rec["fields"].get(f)
            pred = blank_to_none(out.get(f))
            exact, norm = compare(f, pred, gold, url)
            for mode, ok in (("exact", exact), ("normalised", norm)):
                c = counts[f][mode]
                if pred is not None and gold is not None and ok:
                    c["tp"] += 1
                else:
                    if pred is not None:
                        c["fp"] += 1
                    if gold is not None:
                        c["fn"] += 1
            sc = site_counts[f]
            if pred is not None and gold is not None and norm:
                sc["tp"] += 1
            else:
                sc["fp"] += pred is not None
                sc["fn"] += gold is not None
            if not norm:
                kind = "missing" if pred is None else ("spurious" if gold is None else "wrong")
                diffs.append({"id": pid, "site": site, "url": url, "field": f, "kind": kind,
                              "gold": gold, "pred": _jsonable(pred)})
    metrics = {}
    for f in fields:
        metrics[f] = {}
        for mode in ("exact", "normalised"):
            c = counts[f][mode]
            metrics[f][mode] = dict(c, precision=_ratio(c["tp"], c["tp"] + c["fp"]),
                                    recall=_ratio(c["tp"], c["tp"] + c["fn"]))
    site_metrics = {
        s: {f: dict(c, precision=_ratio(c["tp"], c["tp"] + c["fp"]), recall=_ratio(c["tp"], c["tp"] + c["fn"]))
            for f, c in fc.items()}
        for s, fc in by_site.items()
    }
    return {"pages": len(golden), "error_rate": _ratio(len(errors), len(golden)) or 0.0, "errors": errors,
            "fields": metrics, "by_site": site_metrics, "diffs": diffs}


def gate(result, thresholds=DEFAULT_THRESHOLDS, review_ok=True):
    """Return (verdict, reasons). A field with no gold values and no predictions is vacuously fine."""
    reasons = []
    if not review_ok:
        reasons.append("static code review failed")
    if result["error_rate"] > thresholds["max_error_rate"]:
        reasons.append(f"error_rate {result['error_rate']:.2%} > {thresholds['max_error_rate']:.0%}")
    for f, m in result["fields"].items():
        n = m["normalised"]
        p, r = n["precision"], n["recall"]
        if p is not None and p < thresholds["min_precision"]:
            reasons.append(f"{f}: precision {p:.3f} < {thresholds['min_precision']}")
        if r is not None and r < thresholds["min_recall"]:
            reasons.append(f"{f}: recall {r:.3f} < {thresholds['min_recall']}")
    return ("PASS" if not reasons else "BLOCK"), reasons


def _jsonable(v):
    if v is None or isinstance(v, (str, int, float, bool)):
        return v
    return str(v)
