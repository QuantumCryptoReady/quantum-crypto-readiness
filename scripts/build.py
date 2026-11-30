"""Builds the static website into dist/ from config.json, data/chains and content/.

Usage:
  python scripts/build.py            # preview build (allows unfilled [PLACEHOLDERS], shows a banner)
  python scripts/build.py --release  # publishing build: refuses to run if any placeholder is unfilled
"""
import argparse
import datetime as dt
import html
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
sys.path.insert(0, str(ROOT / "scripts"))
from validate import STATUSES, load_chains  # noqa: E402

STATUS_LABELS = {
    "live_default": "Live by default",
    "live_optin": "Live, opt-in",
    "testing": "Testing",
    "planned": "Planned",
    "none": "No public plan found",
    "unverified": "Not yet checked",
}
STATUS_ORDER = {s: i for i, s in enumerate(STATUSES)}
PAGES = [("methodology", "How we rate"), ("disclaimer", "Disclaimer"), ("terms", "Terms of Use"),
         ("privacy", "Privacy Policy"), ("corrections", "Corrections")]
PLACEHOLDER_RE = re.compile(r"\[[A-Z][A-Z ,.:'()/-]*[A-Z)]\b[^\]]*\]")

e = html.escape

CSS = """
:root{--bg:#f7f8fa;--surface:#fff;--text:#14171f;--muted:#5b6272;--line:#e3e6ec;--accent:#3d5afe;--warn-bg:#fff4d6;--warn-text:#6b4d00;
--s-live_default:#0f7b4f;--s-live_optin:#2f8f6a;--s-testing:#2f6fbf;--s-planned:#8a6d00;--s-none:#9a3b3b;--s-unverified:#6b7280}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#0f1115;--surface:#171a21;--text:#e8eaf0;--muted:#a2a9b8;--line:#2a2f3a;--accent:#8c9eff;--warn-bg:#3a2f0b;--warn-text:#ffe08a;
--s-live_default:#4cc38a;--s-live_optin:#6fd1a5;--s-testing:#7fb2f0;--s-planned:#e0c060;--s-none:#f08a8a;--s-unverified:#a2a9b8}}
:root[data-theme="dark"]{--bg:#0f1115;--surface:#171a21;--text:#e8eaf0;--muted:#a2a9b8;--line:#2a2f3a;--accent:#8c9eff;--warn-bg:#3a2f0b;--warn-text:#ffe08a;
--s-live_default:#4cc38a;--s-live_optin:#6fd1a5;--s-testing:#7fb2f0;--s-planned:#e0c060;--s-none:#f08a8a;--s-unverified:#a2a9b8}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:16px/1.6 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
a{color:var(--accent)}.wrap{max-width:980px;margin:0 auto;padding:0 16px}
header.site{border-bottom:1px solid var(--line);background:var(--surface)}header.site .wrap{display:flex;flex-wrap:wrap;gap:8px 20px;align-items:center;justify-content:space-between;padding-top:14px;padding-bottom:14px}
.brand{font-weight:700;text-decoration:none;color:var(--text)}nav a{margin-right:14px;font-size:15px;color:var(--muted);text-decoration:none}nav a:hover{color:var(--text)}
main{padding:28px 0 40px}h1{font-size:clamp(26px,5vw,38px);line-height:1.15;margin:0 0 10px}h2{margin-top:32px}
.lead{color:var(--muted);font-size:18px;margin:0 0 20px;max-width:46em}
.notice{background:var(--warn-bg);color:var(--warn-text);border-radius:10px;padding:12px 14px;font-size:15px;margin:0 0 20px}
.table-scroll{overflow-x:auto;border:1px solid var(--line);border-radius:12px;background:var(--surface)}
table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:11px 12px;border-bottom:1px solid var(--line);vertical-align:top;font-size:15px}
th{font-size:13px;text-transform:uppercase;letter-spacing:.04em;color:var(--muted)}tr:last-child td{border-bottom:0}
.pill{display:inline-block;white-space:nowrap;font-size:13px;font-weight:600;padding:2px 10px;border-radius:99px;border:1.5px solid currentColor}
.pill.live_default{color:var(--s-live_default)}.pill.live_optin{color:var(--s-live_optin)}.pill.testing{color:var(--s-testing)}
.pill.planned{color:var(--s-planned)}.pill.none{color:var(--s-none)}.pill.unverified{color:var(--s-unverified)}
.muted{color:var(--muted)}.card{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:18px;margin:16px 0}
.facts li{margin-bottom:10px}sup a{text-decoration:none}.sources li{margin-bottom:6px;font-size:15px}
.btn{display:inline-block;background:var(--accent);color:#fff;text-decoration:none;font-weight:600;padding:9px 16px;border-radius:9px}
footer{border-top:1px solid var(--line);padding:24px 0 40px;color:var(--muted);font-size:14px}footer p{margin:6px 0}
table.rules td:first-child{white-space:nowrap}
"""


def load_config():
    with open(ROOT / "config.json", encoding="utf-8") as f:
        return json.load(f)


def fill(text, cfg):
    for k, v in cfg.items():
        text = text.replace("{{" + k + "}}", e(str(v)))
    return text


def verify_tag(cfg):
    token = (cfg.get("google_site_verification") or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]{10,100}", token):
        return ""
    return f'<meta name="google-site-verification" content="{token}">'


def layout(title, body, cfg, depth=0, preview=False):
    up = "../" * depth
    nav = f'<a href="{up}index.html">Tracker</a>' + "".join(
        f'<a href="{up}{slug}.html">{e(label)}</a>' for slug, label in PAGES[:2]) + f'<a href="{up}changelog.html">Changes</a>'
    banner = ('<div class="notice"><strong>Preview build.</strong> Placeholders in config.json are not filled in yet. '
              'Do not publish this version.</div>') if preview else ""
    footer_links = " &middot; ".join(f'<a href="{up}{slug}.html">{e(label)}</a>' for slug, label in PAGES)
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title><meta name="description" content="{e(cfg['tagline'])}">
<link rel="stylesheet" href="{up}styles.css">{verify_tag(cfg)}{cfg.get('analytics_snippet') or ''}</head>
<body><header class="site"><div class="wrap"><a class="brand" href="{up}index.html">{e(cfg['site_name'])}</a><nav>{nav}</nav></div></header>
<main><div class="wrap">{banner}{body}</div></main>
<footer><div class="wrap">
<p><strong>Educational information only. Not financial, investment, legal, or security advice.</strong> Ratings describe public technical information about transaction signatures only, not the value, safety, or legitimacy of any asset. Research is AI-assisted and may contain errors; check the cited sources.</p>
<p>Not affiliated with any project listed. Names are trademarks of their respective owners.</p>
<p>{footer_links} &middot; <a href="{e(cfg['corrections_url'])}">Report an error</a></p>
</div></footer></body></html>"""


def pill(status):
    return f'<span class="pill {status}">{e(STATUS_LABELS[status])}</span>'


def load_volume_order():
    """data/volume.json: {"as_of": "YYYY-MM-DD", "source": "...", "order": [chain ids, highest volume first]}"""
    p = ROOT / "data" / "volume.json"
    if not p.exists():
        return None
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def build_index(chains, cfg, preview):
    rows = []
    vol = load_volume_order()
    if vol:
        rank = {cid: i for i, cid in enumerate(vol["order"])}
        ordered = sorted(chains.values(), key=lambda c: (rank.get(c["id"], len(rank)), c["name"].lower()))
        order_note = (f'Networks are listed by 30-day average daily trading volume, highest first '
                      f'(volume data from <a href="https://www.coingecko.com" rel="nofollow noopener">CoinGecko</a>, as of {e(vol["as_of"])}). '
                      'The order is for easy browsing only; it is not a ranking of quality, safety, or investment merit.')
    else:
        ordered = sorted(chains.values(), key=lambda c: (STATUS_ORDER[c["status"]], c["name"].lower()))
        order_note = ""
    for c in ordered:
        rows.append(f"""<tr><td><a href="chains/{e(c['id'])}.html"><strong>{e(c['name'])}</strong></a><br><span class="muted">{e(c['symbol'])}</span></td>
<td>{pill(c['status'])}</td><td>{e(c['status_summary'])}</td><td class="muted">{e(c['last_checked'] or '-')}</td></tr>""")
    counts = {s: sum(1 for c in chains.values() if c["status"] == s) for s in STATUSES}
    summary = " &middot; ".join(f"{pill(s)} {counts[s]}" for s in STATUSES if counts[s])
    body = f"""<h1>{e(cfg['site_name'])}</h1>
<p class="lead">{e(cfg['tagline'])} Every claim links to its source. <a href="methodology.html">How we rate</a>.</p>
<p>{summary}</p>
<div class="table-scroll"><table><thead><tr><th>Network</th><th>Status</th><th>Summary</th><th>Last checked</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></div>
<p class="muted">{order_note}</p>
<p class="muted">Statuses describe transaction signatures only. They are not ratings of any asset's value or safety. See the <a href="disclaimer.html">Disclaimer</a>.</p>"""
    return layout(cfg["site_name"], body, cfg, 0, preview)


def build_chain(c, cfg, preview):
    src_num = {s["id"]: i + 1 for i, s in enumerate(c["sources"])}

    def refs(ids):
        return "".join(f'<sup><a href="#src-{src_num[i]}">[{src_num[i]}]</a></sup>' for i in ids if i in src_num)

    schemes = "".join(
        f"<tr><td>{e(s['name'])}{refs(s.get('sources', []))}</td><td>{'Yes' if s['quantum_vulnerable'] else 'No'}</td></tr>"
        for s in c["signature_schemes"])
    schemes_html = (f'<h2>Signature schemes</h2><div class="table-scroll"><table><thead><tr><th>Scheme</th>'
                    f'<th>Considered vulnerable to quantum attack?</th></tr></thead><tbody>{schemes}</tbody></table></div>') if schemes else ""
    facts = "".join(f"<li>{e(f['text'])}{refs(f['sources'])}</li>" for f in c["facts"])
    facts_html = f'<h2>Key facts</h2><ul class="facts">{facts}</ul>' if facts else ""
    sources = "".join(
        f'<li id="src-{i + 1}">[{i + 1}] <a href="{e(s["url"])}" rel="nofollow noopener noreferrer" target="_blank">{e(s["title"])}</a>, '
        f'{e(s["publisher"])} <span class="muted">({e(s["type"])} source, accessed {e(s["accessed"])})</span></li>'
        for i, s in enumerate(c["sources"]))
    sources_html = f'<h2>Sources</h2><ol class="sources" style="list-style:none;padding:0">{sources}</ol>' if sources else ""
    log = "".join(f"<li><strong>{e(x['date'])}</strong>: {e(x['change'])}</li>" for x in reversed(c["changelog"]))
    log_html = f"<h2>Change log</h2><ul>{log}</ul>" if log else ""
    body = f"""<p><a href="../index.html">&larr; All networks</a></p>
<h1>{e(c['name'])} <span class="muted" style="font-weight:400">{e(c['symbol'])}</span></h1>
<div class="card"><p style="margin-top:0">{pill(c['status'])}</p><p>{e(c['status_summary'])}</p>
<p class="muted" style="margin-bottom:0">Last checked: {e(c['last_checked'] or 'not yet')} &middot; <a href="../methodology.html">What this status means</a></p></div>
{schemes_html}{facts_html}{sources_html}{log_html}
<div class="card">See something wrong or out of date? <a href="{e(cfg['corrections_url'])}">Report a correction</a>.</div>
<p class="muted">This page describes public technical information about {e(c['name'])}'s transaction signatures. It is not a rating of the asset's value, safety, or legitimacy, and not investment advice.</p>"""
    return layout(f"{c['name']} quantum readiness | {cfg['site_name']}", body, cfg, 1, preview)


def build_changelog(chains, cfg, preview):
    entries = [(x["date"], c, x["change"]) for c in chains.values() for x in c["changelog"]]
    entries.sort(key=lambda t: (t[0], t[1]["name"]), reverse=True)
    items = "".join(f'<li><strong>{e(d)}</strong>: <a href="chains/{e(c["id"])}.html">{e(c["name"])}</a>: {e(ch)}</li>'
                    for d, c, ch in entries) or "<li>No changes yet.</li>"
    body = f"<h1>Change log</h1><p class='lead'>Every rating change and why, newest first.</p><ul>{items}</ul>"
    return layout(f"Change log | {cfg['site_name']}", body, cfg, 0, preview)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--release", action="store_true")
    args = ap.parse_args()

    cfg = load_config()
    unfilled = [k for k, v in cfg.items() if isinstance(v, str) and PLACEHOLDER_RE.search(v)]
    if args.release and unfilled:
        print("Refusing to build for release. Fill in these fields in config.json first: " + ", ".join(unfilled))
        sys.exit(1)
    preview = bool(unfilled)

    chains = load_chains(ROOT / "data" / "chains")
    if DIST.exists():
        shutil.rmtree(DIST)
    (DIST / "chains").mkdir(parents=True)
    (DIST / "styles.css").write_text(CSS.strip(), encoding="utf-8")
    (DIST / "index.html").write_text(build_index(chains, cfg, preview), encoding="utf-8")
    (DIST / "changelog.html").write_text(build_changelog(chains, cfg, preview), encoding="utf-8")
    for c in chains.values():
        (DIST / "chains" / f"{c['id']}.html").write_text(build_chain(c, cfg, preview), encoding="utf-8")
    for slug, label in PAGES:
        content = fill((ROOT / "content" / f"{slug}.html").read_text(encoding="utf-8"), cfg)
        (DIST / f"{slug}.html").write_text(layout(f"{label} | {cfg['site_name']}", content, cfg, 0, preview), encoding="utf-8")
    (DIST / "robots.txt").write_text("User-agent: *\nAllow: /\n", encoding="utf-8")
    static = ROOT / "static"
    if static.is_dir():
        for f in static.iterdir():
            if f.is_file():
                shutil.copy(f, DIST / f.name)
    if not preview and cfg.get("site_url", "").startswith("https://"):
        base = cfg["site_url"].rstrip("/")
        urls = ["index.html", "changelog.html"] + [f"{s}.html" for s, _ in PAGES] + [f"chains/{c}.html" for c in chains]
        today = dt.date.today().isoformat()
        sm = "".join(f"<url><loc>{e(base)}/{u}</loc><lastmod>{today}</lastmod></url>" for u in urls)
        (DIST / "sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{sm}</urlset>', encoding="utf-8")
    print(f"Built {len(chains)} chain pages into {DIST}" + (" (PREVIEW: placeholders unfilled: " + ", ".join(unfilled) + ")" if preview else ""))


if __name__ == "__main__":
    main()
