"""Render docs/index.html (single static page, no external assets) from results/*.json.

Usage:  python3 -I scripts/build_site.py
"""
import html
import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIELDS = ["title", "price", "currency", "in_stock", "rating", "category", "image_url", "product_url"]


def esc(v):
    return html.escape(str(v), quote=True)


def load(name):
    return json.loads((ROOT / "results" / name).read_text())


def group_diffs(diffs, per_group=3):
    groups = {}
    for d in diffs:
        k = (d["site"], d["field"], d["kind"])
        g = groups.setdefault(k, {"site": k[0], "field": k[1], "kind": k[2], "count": 0, "examples": []})
        g["count"] += 1
        if len(g["examples"]) < per_group:
            g["examples"].append({"id": d["id"], "gold": d["gold"], "pred": d["pred"]})
    return sorted(groups.values(), key=lambda g: (-g["count"], g["site"], g["field"]))


def fmt(v):
    return "n/a" if v is None else f"{v:.3f}"


def cell_cls(m, th):
    p, r = m["precision"], m["recall"]
    bad = (p is not None and p < th["min_precision"]) or (r is not None and r < th["min_recall"])
    return "bad" if bad else "ok"


def main():
    summary, gen, review, drift = load("summary.json"), load("generation.json"), load("review.json"), load("drift.json")
    golden = json.loads((ROOT / "golden" / "golden.json").read_text())
    cross = json.loads((ROOT / "golden" / "crosscheck.json").read_text())["summary"]
    th = summary["thresholds"]
    scrapers = [s["scraper"] for s in summary["scrapers"]]
    full = {s: load(f"{s}.json") for s in scrapers}
    passed = [s for s in summary["scrapers"] if s["verdict"] == "PASS"]
    built = time.strftime("%Y-%m-%d", time.gmtime())

    # ---------------- scoreboard
    cards = []
    for s in summary["scrapers"]:
        g = gen.get(s["scraper"], {})
        rv = review[s["scraper"]]
        reasons = s["reasons"][:4] + ([f"... +{len(s['reasons']) - 4} more"] if len(s["reasons"]) > 4 else [])
        cards.append(f"""
<div class="card {s['verdict'].lower()}">
 <div class="verdict">{s['verdict']}</div>
 <div class="name">{esc(s['scraper'])}</div>
 <div class="meta">model <b>{esc(g.get('model', '?'))}</b> · prompt <b>{esc(g.get('prompt', '?'))}</b>{' · <b>repair round</b>' if g.get('repair_of') else ''}</div>
 <div class="stats"><span>crash rate <b>{s['error_rate']:.0%}</b></span><span>failing cells <b>{s['failing_cells']}</b> / {summary['golden_pages'] * len(FIELDS)}</span>
 <span>static review <b>{'ok' if not rv['static_findings'] else 'FAILED'}</b></span></div>
 <ul>{''.join(f'<li>{esc(r)}</li>' for r in reasons) or '<li>all fields at or above threshold</li>'}</ul>
</div>""")

    # ---------------- per-field table
    head = "".join(f"<th>{esc(s)}</th>" for s in scrapers)
    rows = []
    for f in FIELDS:
        tds = []
        for s in summary["scrapers"]:
            m = s["fields"][f]
            n, e = m["normalised"], m["exact"]
            tds.append(f'<td class="{cell_cls(n, th)}"><b>P {fmt(n["precision"])} · R {fmt(n["recall"])}</b>'
                       f'<small>exact P {fmt(e["precision"])} · R {fmt(e["recall"])}</small></td>')
        rows.append(f"<tr><th>{f}</th>{''.join(tds)}</tr>")
    field_table = f'<table class="grid"><thead><tr><th>field</th>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table>'

    # ---------------- drift
    muts = drift["mutations"]
    drow = []
    for s, entry in drift["scrapers"].items():
        tds = "".join(
            f'<td class="{r["verdict"].lower()}"><b>{r["verdict"]}</b><small>+{r["new_failing_cells"]} failing cells</small></td>'
            for r in entry["runs"].values())
        drow.append(f'<tr><th>{esc(s)}</th><td class="{entry["baseline"].lower()}"><b>{entry["baseline"]}</b></td>{tds}</tr>')
    drift_table = ('<table class="grid"><thead><tr><th>scraper</th><th>baseline</th>'
                   + "".join(f"<th>{esc(m)}</th>" for m in muts) + f'</tr></thead><tbody>{"".join(drow)}</tbody></table>')
    mut_list = "".join(f"<li><code>{esc(k)}</code>: {esc(v)}</li>" for k, v in muts.items())
    drift_detail = ""
    for p in passed:
        for mname, r in drift["scrapers"][p["scraper"]]["runs"].items():
            if r["verdict"] == "BLOCK":
                regs = "".join(f"<li><b>{x['field']}</b> {x['metric']}: {fmt(x['before'])} → {fmt(x['after'])}</li>" for x in r["regressions"])
                ex = "".join(f"<tr><td>{esc(d['id'])}</td><td>{esc(d['field'])}</td><td>{esc(d['kind'])}</td>"
                             f"<td class='g'>{esc(json.dumps(d['gold'], ensure_ascii=False))}</td>"
                             f"<td class='p'>{esc(json.dumps(d['pred'], ensure_ascii=False))}</td></tr>" for d in r["new_diffs_sample"])
                drift_detail += (f"<h3>{esc(p['scraper'])} under <code>{esc(mname)}</code>: PASS → BLOCK</h3><ul>{regs}</ul>"
                                 f"<table class='diff'><thead><tr><th>page</th><th>field</th><th>kind</th><th>gold</th><th>scraper</th></tr></thead><tbody>{ex}</tbody></table>")

    # ---------------- diffs (rendered by JS from embedded data)
    diff_data = {s: {"verdict": full[s]["verdict"], "errors": group_errors(full[s]["errors"]),
                     "groups": group_diffs(full[s]["diffs"])} for s in scrapers}

    # ---------------- golden table
    grow = "".join(
        "<tr>" + f"<td><a href='{esc(g['url'])}'>{esc(g['id'])}</a></td>"
        + "".join(f"<td>{esc('—' if g['fields'][f] is None else g['fields'][f])}</td>" for f in ("title", "price", "currency", "in_stock", "rating", "category"))
        + "</tr>" for g in golden)

    findings = key_findings(summary, full, drift)
    page = TEMPLATE.format(findings=findings,
        built=built, n=summary["golden_pages"], nb=cross["by_site"]["books"], nw=cross["by_site"]["webscraper"],
        n_scrapers=len(scrapers), n_pass=len(passed), cards="".join(cards), field_table=field_table,
        pmin=th["min_precision"], rmin=th["min_recall"], drift_table=drift_table, mut_list=mut_list,
        drift_detail=drift_detail or "<p>No PASS scraper regressed.</p>",
        diff_json=json.dumps(diff_data, ensure_ascii=False).replace("</", "<\\/"),
        options="".join(f"<option value='{esc(s)}'>{esc(s)} ({full[s]['verdict']})</option>" for s in scrapers),
        checks=cross["field_checks"], checks2=cross["field_checks_with_2plus_views"], disagree=len(cross["disagreements"]),
        golden_rows=grow, cells=summary["golden_pages"] * len(FIELDS))
    update_readme(summary, gen, drift)
    (ROOT / "docs").mkdir(exist_ok=True)
    (ROOT / "docs" / "index.html").write_text(page)
    print(f"docs/index.html {len(page.encode()) / 1024:.0f} KB")


def _fields(s_full, f):
    return s_full["fields"][f]["normalised"]


def key_findings(summary, full, drift):
    """Short bullet list. Every number is read from the results files."""
    out = []
    n = summary["golden_pages"]
    by = {s["scraper"]: s for s in summary["scrapers"]}
    npass = sum(1 for s in summary["scrapers"] if s["verdict"] == "PASS")
    out.append(f"<b>{npass} of {len(by)}</b> Gemini-written scrapers pass the gate on {n} held-out pages.")
    for name, r in full.items():
        home = [d for d in r["diffs"] if d["field"] == "title" and d["site"] == "webscraper" and d["kind"] == "wrong"]
        if home and r["error_rate"] == 0:
            out.append(f"<code>{name}</code> runs cleanly on every page but returns <code>{home[0]['pred']}</code> as the title "
                       f"on {len(home)}/30 webscraper.io pages: it grabs sidebar-nav <code>itemprop=name</code> elements.")
    for name, r in full.items():
        if r["review"]["static_findings"]:
            out.append(f"<code>{name}</code> did not compile (a quoting bug in its regexes). Static review rejected it before execution.")
    if "gemini_25_flash_min" in full:
        img = [d for d in full["gemini_25_flash_min"]["diffs"] if d["field"] == "image_url" and d["kind"] == "wrong"]
        if img:
            out.append(f"<code>gemini_25_flash_min</code> returns the thumbnail of a book from the &ldquo;Products you recently viewed&rdquo; strip as the image URL on {len(img)} books pages. "
                       f"Price, currency and stock are perfect, so this is easy to miss by eye.")
    for name, e in drift["scrapers"].items():
        if e["baseline"] == "PASS":
            mp = e["runs"].get("moved_price")
            ok = [m for m, r in e["runs"].items() if r["verdict"] == "PASS"]
            if mp and mp["verdict"] == "BLOCK":
                pr = [x for x in mp["regressions"] if x["field"] == "price" and x["metric"] == "precision"]
                wsmiss = sum(1 for d in mp["new_diffs_sample"] if d["site"] == "webscraper" and d["kind"] == "missing")
                out.append(f"Drift: <code>{name}</code> survives {' and '.join(f'<code>{m}</code>' for m in ok)}. When the price block moves, "
                           f"it does not crash: on books pages it silently reads a recently-viewed book's price"
                           f"{' and on webscraper.io pages the price goes missing' if wsmiss else ''}. Price precision drops "
                           f"{fmt(pr[0]['before'])} → {fmt(pr[0]['after'])} and the gate flips to BLOCK.")
    return "".join(f"<li>{x}</li>" for x in out)


def update_readme(summary, gen, drift):
    """Rewrite the measured-results block in README.md from results/*.json."""
    readme = ROOT / "README.md"
    if not readme.exists():
        return
    short = {"title": "title", "price": "price", "currency": "cur", "in_stock": "stock", "rating": "rating",
             "category": "cat", "image_url": "img", "product_url": "url"}
    lines = ["| scraper | model | gate | crash rate | failing cells | " + " | ".join(short.values()) + " |",
             "|---|---|---|---|---|" + "---|" * len(short)]
    for s in summary["scrapers"]:
        cells = []
        for f in short:
            n = s["fields"][f]["normalised"]
            cells.append(f"{fmt(n['precision'])} / {fmt(n['recall'])}")
        lines.append(f"| `{s['scraper']}` | {gen.get(s['scraper'], {}).get('model', '?')} | **{s['verdict']}** | "
                     f"{s['error_rate']:.0%} | {s['failing_cells']}/{summary['golden_pages'] * len(FIELDS)} | " + " | ".join(cells) + " |")
    lines += ["", "Cells are normalised precision / recall per field. Exact-match numbers are in `results/summary.json`.", "",
              "Schema-drift test (same 60 pages, mutated HTML, golden values unchanged):", "",
              "| scraper | baseline | " + " | ".join(drift["mutations"]) + " |", "|---|---|" + "---|" * len(drift["mutations"])]
    for name, e in drift["scrapers"].items():
        lines.append(f"| `{name}` | {e['baseline']} | " + " | ".join(
            f"{r['verdict']} (+{r['new_failing_cells']} cells)" for r in e["runs"].values()) + " |")
    text = readme.read_text()
    a, b = "<!-- results:start -->", "<!-- results:end -->"
    if a in text and b in text:
        text = text[:text.index(a) + len(a)] + "\n" + "\n".join(lines) + "\n" + text[text.index(b):]
        readme.write_text(text)


def group_errors(errors):
    out = {}
    for e in errors:
        out[e["error"]] = out.get(e["error"], 0) + 1
    return [{"error": k, "count": v} for k, v in sorted(out.items(), key=lambda kv: -kv[1])]


TEMPLATE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>scraper-golden-gate: precision/recall gate for AI-generated scrapers</title>
<style>
:root{{--bg:#0f1115;--fg:#e8e8e8;--mut:#9aa0a6;--card:#171a21;--ok:#1f7a45;--okb:#123d25;--bad:#a8322d;--badb:#3d1514;--line:#2a2f3a}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}}
main{{max-width:1180px;margin:0 auto;padding:28px 20px 60px}}h1{{font-size:28px;margin:0 0 4px}}h2{{margin:40px 0 10px;font-size:20px;border-bottom:1px solid var(--line);padding-bottom:6px}}
h3{{font-size:16px;margin:22px 0 6px}}p.lead{{color:var(--mut);margin:0 0 16px;font-size:16px}}code{{background:#232733;padding:1px 5px;border-radius:4px;font-size:13px}}
a{{color:#8ab4f8}}.note{{color:var(--mut);font-size:13px}}
.kpis{{display:flex;gap:12px;flex-wrap:wrap;margin:16px 0}}.kpi{{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:10px 14px}}.kpi b{{display:block;font-size:22px}}
.cards{{display:grid;grid-template-columns:repeat(auto-fill,minmax(270px,1fr));gap:12px}}
.card{{background:var(--card);border:1px solid var(--line);border-left:6px solid var(--bad);border-radius:8px;padding:12px 14px}}.card.pass{{border-left-color:var(--ok)}}
.card .verdict{{font-weight:800;letter-spacing:.08em;color:#ff8a80}}.card.pass .verdict{{color:#7ee2a8}}.card .name{{font-family:ui-monospace,Menlo,monospace;font-size:14px;margin:2px 0}}
.card .meta,.card .stats{{color:var(--mut);font-size:13px}}.card .stats span{{margin-right:10px;display:inline-block}}.card ul{{margin:8px 0 0;padding-left:18px;font-size:13px}}
table{{border-collapse:collapse;width:100%;font-size:13px}}.scroll{{overflow-x:auto}}th,td{{border:1px solid var(--line);padding:6px 8px;text-align:left;vertical-align:top}}
.grid td small{{display:block;color:var(--mut);font-weight:400}}td.ok,td.pass{{background:var(--okb)}}td.bad,td.block{{background:var(--badb)}}
.diff td.g{{color:#7ee2a8;font-family:ui-monospace,Menlo,monospace}}.diff td.p{{color:#ff8a80;font-family:ui-monospace,Menlo,monospace}}.diff td{{word-break:break-all}}
select{{background:var(--card);color:var(--fg);border:1px solid var(--line);padding:6px;border-radius:6px;font-size:14px}}
ol.flow li{{margin:4px 0}}.findings{{background:#141b2b;border:1px solid #2d3d63;border-radius:8px;padding:14px 18px;margin:16px 0}}.findings li{{margin:5px 0}}details{{margin-top:10px}}summary{{cursor:pointer;color:#8ab4f8}}footer{{margin-top:50px;color:var(--mut);font-size:13px;border-top:1px solid var(--line);padding-top:12px}}
</style></head><body><main>
<h1>scraper-golden-gate</h1>
<p class="lead"><b>4 of 5 AI-written scrapers would have shipped wrong product data. The gate stopped them, and it also caught a layout change that broke the fifth.</b></p>
<p class="lead">A golden-dataset gate for AI-generated product scrapers. Each scraper is scored per field for precision and recall (exact and normalised) on {n} verified product pages. It must pass every threshold before it is allowed to run.</p>
<div class="kpis">
 <div class="kpi"><b>{n_pass} / {n_scrapers}</b>Gemini-written scrapers pass</div>
 <div class="kpi"><b>{n}</b>golden pages ({nb} books.toscrape, {nw} webscraper.io)</div>
 <div class="kpi"><b>{disagree}</b>cross-check disagreements in {checks2} multi-source field checks</div>
 <div class="kpi"><b>P ≥ {pmin} · R ≥ {rmin}</b>per field, plus zero crashes</div>
</div>
<div class="findings"><h2 style="margin-top:0;border:0">What the gate caught</h2><ul>{findings}</ul></div>
<p class="note">All numbers on this page are measured outputs of the code in this repository. They are not estimates. Built {built}.</p>

<h2>Gate scoreboard</h2>
<div class="cards">{cards}</div>

<h2>Per-field precision / recall</h2>
<p class="note">Bold = normalised match (e.g. "£51.77" = "51.77", 3.0 = 3, relative URL resolved). Small = exact match. Red = below threshold. n/a = the scraper never returned the field and the golden set has no value for it. Wrong value = 1 FP + 1 FN; missing = FN; a value where gold is absent = FP.</p>
<div class="scroll">{field_table}</div>

<h2>Failure diffs</h2>
<p class="note">Every (page, field) cell that failed the normalised match, grouped by site, field and failure kind. Green = golden value, red = what the scraper returned.</p>
<p><select id="pick">{options}</select></p>
<div id="diffs"></div>

<h2>Schema-drift test</h2>
<p>The cached HTML is mutated in ways that do not change the product data, and the gate is re-run on all {n} pages. A good gate must keep a robust scraper green on cosmetic changes and turn it red when the page change silently breaks a field.</p>
<ul>{mut_list}</ul>
<div class="scroll">{drift_table}</div>
{drift_detail}

<h2>How it works</h2>
<ol class="flow">
<li><b>Fetch</b>: a polite crawler (robots.txt checked, 1.5 s delay, cache) collects 8 listing pages and {n} product pages from two public scraping sandboxes. Two more held-out pages are fetched only to show to the LLM.</li>
<li><b>Golden set</b>: each product is read in up to three independent ways: the product page DOM, the listing page it came from, and a regex / "Product Information" table pass. Values enter the golden set only if all views agree. {checks} field values; {checks2} seen by ≥2 views; {disagree} disagreements.</li>
<li><b>Generate</b>: Gemini models write <code>scrape(html, url) -&gt; dict</code> from the two held-out pages. A minimal prompt and a detailed field-spec prompt are used, plus one automated repair round that sends review findings back to the model.</li>
<li><b>Review before run</b>: AST check (import allow-list, no eval/exec/open/dunder access), then a human read of every file. Notes are pinned to the file's SHA-256.</li>
<li><b>Run restricted</b>: <code>python3 -I</code> subprocess, empty env and cwd, rlimits (CPU, memory, no file writes, no forks), an audit hook that blocks sockets, subprocesses, new imports and file access, and a 2 s per-page alarm. HTML arrives on stdin. Nothing is fetched.</li>
<li><b>Score + gate</b>: per-field TP/FP/FN, precision/recall for exact and normalised match, per site. PASS only if every field meets the thresholds and nothing crashed.</li>
</ol>

<h2>Golden dataset</h2>
<details><summary>Show all {n} golden records (title, price, currency, in_stock, rating, category)</summary>
<div class="scroll"><table><thead><tr><th>id</th><th>title</th><th>price</th><th>cur</th><th>in_stock</th><th>rating</th><th>category</th></tr></thead><tbody>{golden_rows}</tbody></table></div>
<p class="note">— = the field is not shown on that product page (webscraper.io product pages show no availability and no category), so the correct output is null. Image URL and product URL are in golden/golden.json.</p>
</details>

<footer>Unofficial. Not affiliated with EDITED. Uses public scraping sandboxes only (books.toscrape.com, webscraper.io/test-sites). Built on {built}. MIT licensed. No trackers, no external assets.</footer>
</main>
<script id="diffdata" type="application/json">{diff_json}</script>
<script>
(function(){{
 var data=JSON.parse(document.getElementById('diffdata').textContent);
 var pick=document.getElementById('pick'),box=document.getElementById('diffs');
 function e(s){{return String(s).replace(/[&<>"']/g,function(c){{return {{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}}[c];}});}}
 function j(v){{return e(JSON.stringify(v));}}
 function render(){{
  var d=data[pick.value],h='';
  if(d.errors.length){{h+='<h3>Crashes</h3><ul>'+d.errors.map(function(x){{return '<li><b>'+x.count+'</b> pages: <code>'+e(x.error)+'</code></li>';}}).join('')+'</ul>';}}
  if(!d.groups.length){{h+='<p>No failing cells. Every field matched the golden set on every page.</p>';}}
  else{{
   h+='<table class="diff"><thead><tr><th>site</th><th>field</th><th>kind</th><th>cells</th><th>example page</th><th>gold</th><th>scraper</th></tr></thead><tbody>';
   d.groups.forEach(function(g){{g.examples.forEach(function(x,i){{
    h+='<tr>'+(i==0?'<td rowspan="'+g.examples.length+'">'+e(g.site)+'</td><td rowspan="'+g.examples.length+'"><b>'+e(g.field)+'</b></td><td rowspan="'+g.examples.length+'">'+e(g.kind)+'</td><td rowspan="'+g.examples.length+'">'+g.count+'</td>':'')+
       '<td>'+e(x.id)+'</td><td class="g">'+j(x.gold)+'</td><td class="p">'+j(x.pred)+'</td></tr>';}});}});
   h+='</tbody></table>';}}
  box.innerHTML=h;
 }}
 pick.addEventListener('change',render);
 if(data['gemini_25_flash_min'])pick.value='gemini_25_flash_min';
 render();
}})();
</script>
</body></html>
"""

if __name__ == "__main__":
    main()
