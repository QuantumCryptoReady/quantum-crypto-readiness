"""Builds the static website into dist/ from config.json, data/chains and content/.

Usage:
  python scripts/build.py            # preview build (allows unfilled [PLACEHOLDERS], shows a banner)
  python scripts/build.py --release  # publishing build: refuses to run if any placeholder is unfilled
"""
import argparse
import datetime as dt
import email.utils
import html
import json
import re
import shutil
import sys
import urllib.parse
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

PAGES = [
    ("guide", "Exposure Guide", "Plain-English guide to how quantum computers threaten blockchain signatures, address reuse, and post-quantum schemes."),
    ("sponsor", "Sponsor", "Non-conflicting sponsorship options with a strict editorial firewall."),
    ("methodology", "How we rate", "Rating criteria, primary-source evidence rules, and our editorial independence policy."),
    ("disclaimer", "Disclaimer", "Educational technical information only. Not financial, investment, legal, or security advice."),
    ("terms", "Terms of Use", "Terms of Use for Quantum Crypto Readiness."),
    ("privacy", "Privacy Policy", "Privacy Policy for Quantum Crypto Readiness."),
    ("corrections", "Corrections", "Report a correction or primary-source update for any tracked blockchain network."),
]

PLACEHOLDER_RE = re.compile(r"\[[A-Z][A-Z ,.:'()/-]*[A-Z)]\b[^\]]*\]")

e = html.escape

BRAND_SVG = (
    '<svg class="brand-mark" width="28" height="28" viewBox="0 0 64 64" fill="none" aria-hidden="true">'
    '<rect width="64" height="64" rx="14" fill="#121620" stroke="#2a3347" stroke-width="2"/>'
    '<path d="M32 11L49 18.5V31.5C49 42.5 41.8 50.6 32 54C22.2 50.6 15 42.5 15 31.5V18.5L32 11Z" '
    'fill="#161f33" stroke="#6366f1" stroke-width="2.8" stroke-linejoin="round"/>'
    '<circle cx="32" cy="31" r="7" stroke="#34d399" stroke-width="2.6"/>'
    '<circle cx="32" cy="31" r="2.4" fill="#34d399"/>'
    '<path d="M32 19V24M32 38V43M21 31H25M39 31H43" stroke="#818cf8" stroke-width="2.2" stroke-linecap="round"/>'
    '</svg>'
)

CSS = """
:root{
  --bg:#090c12;--bg-subtle:#0d1119;--surface:#111621;--surface-2:#171e2c;--surface-hover:#1c2536;
  --text:#f8fafc;--text-2:#cbd5e1;--muted:#94a3b8;--line:#1f293b;--line-strong:#314058;
  --accent:#818cf8;--accent-solid:#6366f1;--accent-hover:#4f46e5;--accent-soft:rgba(99,102,241,.13);
  --warn-bg:#332609;--warn-text:#fde68a;--warn-border:#6b4f12;
  --s-live_default:#34d399;--s-live_default-bg:rgba(52,211,153,.11);
  --s-live_optin:#2dd4bf;--s-live_optin-bg:rgba(45,212,191,.11);
  --s-testing:#60a5fa;--s-testing-bg:rgba(96,165,250,.11);
  --s-planned:#fbbf24;--s-planned-bg:rgba(251,191,36,.11);
  --s-none:#f87171;--s-none-bg:rgba(248,113,113,.11);
  --s-unverified:#94a3b8;--s-unverified-bg:rgba(148,163,184,.12);
  --mono:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;
}
:root[data-theme="light"]{
  --bg:#f8fafc;--bg-subtle:#f1f5f9;--surface:#ffffff;--surface-2:#f1f5f9;--surface-hover:#f1f5f9;
  --text:#0f172a;--text-2:#334155;--muted:#64748b;--line:#e2e8f0;--line-strong:#cbd5e1;
  --accent:#4f46e5;--accent-solid:#4f46e5;--accent-hover:#4338ca;--accent-soft:rgba(79,70,229,.08);
  --warn-bg:#fef3c7;--warn-text:#78350f;--warn-border:#f59e0b;
  --s-live_default:#059669;--s-live_default-bg:rgba(5,150,105,.09);
  --s-live_optin:#0d9488;--s-live_optin-bg:rgba(13,148,136,.09);
  --s-testing:#2563eb;--s-testing-bg:rgba(37,99,235,.08);
  --s-planned:#b45309;--s-planned-bg:rgba(180,83,9,.09);
  --s-none:#dc2626;--s-none-bg:rgba(220,38,38,.08);
  --s-unverified:#64748b;--s-unverified-bg:rgba(100,116,139,.1);
}
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{
  margin:0;color:var(--text);
  background-color:var(--bg);
  background-image:radial-gradient(ellipse 70% 340px at 50% -130px,rgba(99,102,241,.13),transparent 72%);
  background-repeat:no-repeat;
  font:15px/1.62 system-ui,-apple-system,"Segoe UI",Roboto,Inter,sans-serif;
  -webkit-font-smoothing:antialiased;
}
a{color:var(--accent);text-decoration-thickness:1px;text-underline-offset:3px}
a:hover{color:var(--text)}
.wrap{max-width:1120px;margin:0 auto;padding:0 24px}
.wrap-narrow{max-width:820px}
header.site{
  position:sticky;top:0;z-index:40;
  border-bottom:1px solid var(--line);
  background:color-mix(in srgb,var(--bg) 86%,transparent);
  backdrop-filter:blur(14px);
}
header.site .wrap{
  display:flex;flex-wrap:wrap;gap:10px 18px;align-items:center;justify-content:space-between;
  padding-top:12px;padding-bottom:12px;
}
.brand{
  display:inline-flex;align-items:center;gap:10px;
  font-weight:700;font-size:15px;letter-spacing:-.015em;text-decoration:none;color:var(--text);
}
.brand:hover{color:var(--text)}
.brand-mark{flex-shrink:0}
nav.main-nav{display:flex;flex-wrap:wrap;align-items:center;gap:2px 6px}
nav.main-nav a{
  font-size:13.5px;font-weight:500;color:var(--muted);text-decoration:none;
  padding:6px 10px;border-radius:8px;transition:color .15s,background .15s;white-space:nowrap;
}
nav.main-nav a:hover,nav.main-nav a[aria-current="page"]{color:var(--text);background:var(--surface)}
nav.main-nav a.nav-pro{
  color:var(--text);background:var(--surface);border:1px solid var(--line-strong);
  font-weight:600;padding:5px 11px;margin-left:4px;
}
nav.main-nav a.nav-pro:hover{border-color:var(--accent);color:var(--accent)}
.theme-btn{
  background:transparent;color:var(--muted);border:1px solid var(--line);
  border-radius:8px;padding:5px 9px;font-size:12.5px;font-weight:500;cursor:pointer;line-height:1.2;
  transition:border-color .15s,color .15s;margin-left:2px;
}
.theme-btn:hover{border-color:var(--line-strong);color:var(--text)}

main{padding:32px 0 64px}
h1{font-size:clamp(26px,3.6vw,36px);line-height:1.15;letter-spacing:-.03em;margin:0 0 10px;font-weight:750}
h2{font-size:clamp(19px,2.2vw,22px);letter-spacing:-.018em;margin:36px 0 12px;line-height:1.25}
h3{font-size:16px;margin:20px 0 8px;line-height:1.35}
p{margin:0 0 14px}
.lead{color:var(--muted);font-size:16px;line-height:1.6;margin:0 0 20px;max-width:56em}
.eyebrow{
  display:inline-flex;align-items:center;gap:8px;
  font:500 12.5px/1.3 var(--mono);color:var(--muted);
  margin-bottom:10px;
}
.eyebrow .dot{width:7px;height:7px;border-radius:99px;background:var(--s-live_default);flex-shrink:0}
.eyebrow .eyebrow-txt{line-height:1.35}

.hero-head{
  display:flex;flex-wrap:wrap;align-items:flex-end;justify-content:space-between;gap:14px 28px;
  margin-bottom:18px;
}
.hero-copy{max-width:680px}
.hero-copy h1{font-size:clamp(26px,3.4vw,34px);margin-bottom:6px;letter-spacing:-.03em}
.hero-copy .lead{font-size:15px;margin-bottom:0}
.hero-actions{display:flex;align-items:center;gap:10px;flex-shrink:0}

.notice{
  background:var(--warn-bg);color:var(--warn-text);border:1px solid var(--warn-border);
  border-radius:10px;padding:12px 16px;font-size:14px;margin:0 0 20px;
}

.deck{margin:0 0 14px}
.stage-tiles{
  display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:10px;margin-bottom:12px;
}
.stage-tile{
  text-align:left;background:var(--surface);border:1px solid var(--line);border-top:2.5px solid var(--line-strong);
  border-radius:10px;padding:11px 13px;cursor:pointer;transition:background .15s,border-color .15s,transform .12s;
  display:flex;flex-direction:column;gap:4px;font:inherit;color:inherit;
}
.stage-tile:hover{background:var(--surface-hover);border-color:var(--line-strong);transform:translateY(-1px)}
.stage-tile.live_default{border-top-color:var(--s-live_default)}
.stage-tile.live_optin{border-top-color:var(--s-live_optin)}
.stage-tile.testing{border-top-color:var(--s-testing)}
.stage-tile.planned{border-top-color:var(--s-planned)}
.stage-tile.none{border-top-color:var(--s-none)}
.stage-tile.active{
  background:var(--accent-soft);border-color:var(--accent-solid);
}
.stage-tile .st-top{display:flex;align-items:baseline;justify-content:space-between;gap:6px}
.stage-tile .st-num{font:700 22px/1 var(--mono);color:var(--text)}
.stage-tile.live_default .st-num{color:var(--s-live_default)}
.stage-tile.live_optin .st-num{color:var(--s-live_optin)}
.stage-tile.testing .st-num{color:var(--s-testing)}
.stage-tile.planned .st-num{color:var(--s-planned)}
.stage-tile.none .st-num{color:var(--s-none)}
.stage-tile .st-pct{font:500 11px/1 var(--mono);color:var(--muted)}
.stage-tile .st-lbl{font-size:12.5px;font-weight:600;color:var(--text-2);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}

.net-cell{display:flex;align-items:center;gap:11px}
.net-icon{
  width:34px;height:34px;border-radius:9px;flex-shrink:0;
  background:var(--surface-2);border:1px solid var(--line);
  display:inline-flex;align-items:center;justify-content:center;
  font:700 10.5px/1 var(--mono);color:var(--text-2);letter-spacing:-.02em;
}
.net-icon.pq{
  color:var(--s-live_default);background:var(--s-live_default-bg);
  border-color:color-mix(in srgb,var(--s-live_default) 38%,transparent);
}
.mini-steps{display:grid;grid-template-columns:repeat(5,1fr);gap:3px;width:78px;margin-top:7px}
.mini-step{height:3.5px;border-radius:99px;background:var(--surface-2)}
.mini-step.on.live_default{background:var(--s-live_default)}
.mini-step.on.live_optin{background:var(--s-live_optin)}
.mini-step.on.testing{background:var(--s-testing)}
.mini-step.on.planned{background:var(--s-planned)}
.mini-step.on.none{background:var(--s-none)}
.snapshot{
  background:var(--surface);border:1px solid var(--line);border-radius:12px;
  padding:16px 18px;margin:0 0 18px;
}
.snapshot-head{
  display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:6px 12px;
  margin-bottom:10px;font-size:13px;color:var(--muted);
}
.snapshot-head strong{color:var(--text);font-size:13.5px}
.bar-track{
  display:flex;height:6px;border-radius:99px;overflow:hidden;background:var(--surface-2);
  gap:2px;margin-bottom:12px;
}
.bar-seg{height:100%;min-width:6px;transition:opacity .15s}
.bar-seg.live_default{background:var(--s-live_default)}
.bar-seg.live_optin{background:var(--s-live_optin)}
.bar-seg.testing{background:var(--s-testing)}
.bar-seg.planned{background:var(--s-planned)}
.bar-seg.none{background:var(--s-none)}
.bar-seg.unverified{background:var(--s-unverified)}

.filter-pills{display:flex;flex-wrap:wrap;gap:6px}
.filter-pill{
  display:inline-flex;align-items:center;gap:6px;
  font:500 12.5px/1.2 inherit;padding:5px 11px;border-radius:99px;
  background:var(--surface);color:var(--text-2);border:1px solid var(--line);
  cursor:pointer;transition:all .15s;
}
.filter-pill:hover{border-color:var(--line-strong);background:var(--surface-2)}
.filter-pill .swatch{width:7px;height:7px;border-radius:99px;display:inline-block;flex-shrink:0}
.filter-pill .cnt{color:var(--muted);font:600 11.5px/1 var(--mono)}
.filter-pill.active{
  border-color:var(--accent-solid);background:var(--accent-soft);color:var(--text);font-weight:600;
}
.filter-pill.active .cnt{color:var(--accent)}

.controls{
  display:grid;grid-template-columns:minmax(220px,1fr) auto auto;gap:8px;
  align-items:center;margin-top:12px;
}
.search-wrap{position:relative}
.search-input,.select-input{
  width:100%;background:var(--surface);color:var(--text);border:1px solid var(--line);
  border-radius:9px;padding:8px 12px;font:13.5px/1.3 inherit;
  transition:border-color .15s,background .15s;
}
.search-input::placeholder{color:var(--muted)}
.search-input{padding-right:32px}
.search-input:focus,.select-input:focus{outline:none;border-color:var(--accent-solid)}
.search-clear{
  position:absolute;right:7px;top:50%;transform:translateY(-50%);
  background:transparent;border:0;color:var(--muted);font-size:17px;cursor:pointer;
  padding:2px 6px;display:none;
}
.search-clear.show{display:block}
.results-meta{
  display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px;
  font-size:12.5px;color:var(--muted);margin-top:10px;
}
.reset-btn{
  background:transparent;border:1px solid var(--line-strong);color:var(--text-2);
  border-radius:7px;padding:3px 9px;font:600 12px/1.2 inherit;cursor:pointer;display:none;
}
.reset-btn.show{display:inline-block}
.reset-btn:hover{border-color:var(--accent);color:var(--accent)}

.table-scroll{
  overflow-x:auto;border:1px solid var(--line);border-radius:12px;
  background:var(--surface);
}
table{width:100%;border-collapse:collapse}
th,td{text-align:left;padding:13px 14px;border-bottom:1px solid var(--line);vertical-align:top;font-size:14px}
th{
  font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.06em;
  color:var(--muted);background:var(--bg-subtle);white-space:nowrap;padding-top:11px;padding-bottom:11px;
}
th.sortable{cursor:pointer;user-select:none}
th.sortable:hover{color:var(--text)}
th.sortable::after{content:" ↕";opacity:.35;font-size:10.5px}
th.sortable[data-dir="asc"]::after{content:" ↑";opacity:1;color:var(--accent)}
th.sortable[data-dir="desc"]::after{content:" ↓";opacity:1;color:var(--accent)}
tbody tr{transition:background .12s}
tbody tr[data-href]{cursor:pointer}
tbody tr:hover{background:var(--surface-hover)}
tr:last-child td{border-bottom:0}
.col-rank{width:50px;color:var(--muted);font:500 12.5px/1.4 var(--mono)}
.col-net{min-width:155px}
.col-net a{font-weight:650;text-decoration:none;color:var(--text);display:inline-flex;align-items:center;gap:5px}
.col-net a .arrow{opacity:0;color:var(--accent);font-size:13px;transition:opacity .15s,transform .15s}
tbody tr:hover .col-net a{color:var(--accent)}
tbody tr:hover .col-net a .arrow{opacity:1;transform:translateX(2px)}
.ticker{display:inline-block;font:500 11.5px/1.2 var(--mono);color:var(--muted);margin-top:3px;letter-spacing:.03em}
.rank-inline{display:none;font:500 11px/1 var(--mono);color:var(--muted);margin-left:6px}
.col-status{white-space:nowrap}
.col-schemes{min-width:160px}
.col-summary{min-width:250px;color:var(--text-2);line-height:1.52}
.col-checked{white-space:nowrap;font:500 12px/1.4 var(--mono);color:var(--text-2)}
.src-mini{display:block;font:500 11.5px/1.3 system-ui,sans-serif;color:var(--muted);margin-top:3px}

.pill{
  display:inline-flex;align-items:center;gap:6px;white-space:nowrap;
  font-size:12px;font-weight:600;padding:3px 10px;border-radius:99px;
  border:1px solid color-mix(in srgb,currentColor 45%,transparent);
}
.pill.live_default{color:var(--s-live_default);background:var(--s-live_default-bg)}
.pill.live_optin{color:var(--s-live_optin);background:var(--s-live_optin-bg)}
.pill.testing{color:var(--s-testing);background:var(--s-testing-bg)}
.pill.planned{color:var(--s-planned);background:var(--s-planned-bg)}
.pill.none{color:var(--s-none);background:var(--s-none-bg)}
.pill.unverified{color:var(--s-unverified);background:var(--s-unverified-bg)}

.scheme-list{display:flex;flex-wrap:wrap;gap:5px}
.scheme-tag{
  display:inline-flex;align-items:center;gap:4px;font:500 11.5px/1.25 var(--mono);
  padding:2.5px 7px;border-radius:6px;background:var(--bg-subtle);
  border:1px solid var(--line);color:var(--text-2);white-space:nowrap;
}
.scheme-tag.pq{
  color:var(--s-live_default);background:var(--s-live_default-bg);
  border-color:color-mix(in srgb,var(--s-live_default) 40%,transparent);font-weight:600;
}
.vuln-yes{color:var(--s-none);font-weight:600}
.vuln-no{color:var(--s-live_default);font-weight:600}

.muted{color:var(--muted)}
.card{
  background:var(--surface);border:1px solid var(--line);border-radius:12px;
  padding:20px 22px;margin:18px 0;
}
.card-accent{
  border-color:color-mix(in srgb,var(--accent-solid) 40%,var(--line));
  background:linear-gradient(135deg,color-mix(in srgb,var(--accent-soft) 55%,var(--surface)),var(--surface));
}
.card-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(270px,1fr));gap:16px;margin:18px 0}
.card-grid .card{margin:0}

.btn{
  display:inline-flex;align-items:center;justify-content:center;gap:8px;
  background:var(--accent-solid);color:#fff;text-decoration:none;font-weight:600;
  font-size:14px;padding:9px 16px;border-radius:9px;border:1px solid transparent;
  cursor:pointer;transition:background .15s;
}
.btn:hover{background:var(--accent-hover);color:#fff}
.btn-secondary{
  background:var(--surface-2);color:var(--text);border-color:var(--line-strong);
}
.btn-secondary:hover{background:var(--surface-hover);color:var(--text);border-color:var(--accent)}
.btn-row{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin-top:14px}

.alerts-box{
  display:grid;grid-template-columns:1.25fr 1fr;gap:18px 28px;align-items:center;
  background:var(--surface);border:1px solid var(--line);border-radius:12px;
  padding:22px 24px;margin:28px 0 24px;
}
.alerts-box h2{margin:0 0 6px;font-size:17.5px}
.alerts-box p{margin:0;color:var(--muted);font-size:14px}
.alerts-form{display:flex;flex-wrap:wrap;gap:8px}
.alerts-form input[type="email"]{
  flex:1 1 190px;background:var(--bg);color:var(--text);border:1px solid var(--line-strong);
  border-radius:9px;padding:9px 12px;font:14px/1.3 inherit;
}
.alerts-form input[type="email"]:focus{outline:none;border-color:var(--accent-solid)}
.alerts-meta{font-size:12px;color:var(--muted);margin-top:7px;width:100%}

.pro-kicker{
  display:inline-block;font-size:11px;font-weight:700;text-transform:uppercase;
  letter-spacing:.08em;color:var(--accent);margin-bottom:6px;
}

.faq-list{border-top:1px solid var(--line);margin-top:14px}
.faq-item{border-bottom:1px solid var(--line)}
.faq-item summary{
  list-style:none;cursor:pointer;padding:14px 0;font-weight:600;font-size:14.5px;color:var(--text);
  display:flex;align-items:center;justify-content:space-between;gap:12px;
}
.faq-item summary::-webkit-details-marker{display:none}
.faq-item summary::after{content:"+";color:var(--muted);font:500 18px/1 var(--mono);flex-shrink:0}
.faq-item[open] summary::after{content:"−";color:var(--accent)}
.faq-item p{margin:0 0 14px;color:var(--muted);font-size:14px;max-width:70ch}

/* Compare Tool — clean 2-network side-by-side spec sheet */
.cmp-bar{
  background:var(--surface);border:1px solid var(--line);border-radius:12px;
  padding:16px 18px;margin-bottom:20px;
}
.cmp-pickers{
  display:grid;grid-template-columns:1fr auto 1fr;gap:10px;align-items:end;margin-top:12px;
}
.cmp-slot label{
  display:block;font:600 11px/1.2 var(--mono);text-transform:uppercase;letter-spacing:.06em;
  color:var(--muted);margin-bottom:6px;
}
.swap-btn{
  background:var(--surface-2);border:1px solid var(--line-strong);color:var(--text-2);
  border-radius:9px;width:38px;height:36px;display:inline-flex;align-items:center;justify-content:center;
  cursor:pointer;font-size:15px;transition:border-color .15s,color .15s;
}
.swap-btn:hover{border-color:var(--accent);color:var(--accent)}

.vs-sheet{
  background:var(--surface);border:1px solid var(--line);border-radius:12px;overflow:hidden;
}
.vs-row{
  display:grid;grid-template-columns:180px 1fr 1fr;border-bottom:1px solid var(--line);
}
.vs-row:last-child{border-bottom:0}
.vs-row.vs-head{background:var(--bg-subtle)}
.vs-label{
  padding:15px 16px;font:600 11.5px/1.4 var(--mono);text-transform:uppercase;letter-spacing:.05em;
  color:var(--muted);border-right:1px solid var(--line);display:flex;align-items:flex-start;
}
.vs-cell{
  padding:15px 20px;border-right:1px solid var(--line);font-size:14px;color:var(--text-2);
}
.vs-cell:last-child{border-right:0}
.vs-head .vs-cell{padding:20px;border-top:3px solid var(--accent-solid)}
.vs-head .vs-cell.live_default{border-top-color:var(--s-live_default)}
.vs-head .vs-cell.live_optin{border-top-color:var(--s-live_optin)}
.vs-head .vs-cell.testing{border-top-color:var(--s-testing)}
.vs-head .vs-cell.planned{border-top-color:var(--s-planned)}
.vs-head .vs-cell.none{border-top-color:var(--s-none)}
.vs-head .vs-cell.unverified{border-top-color:var(--s-unverified)}
.vs-name{font-size:20px;font-weight:750;letter-spacing:-.02em;line-height:1.2;margin:0}
.vs-name a{color:var(--text);text-decoration:none}
.vs-name a:hover{color:var(--accent)}
.vs-sub{font:500 12px/1.3 var(--mono);color:var(--muted);margin:4px 0 12px}
.vs-meter{margin-top:12px}
.vs-meter-lbl{display:flex;justify-content:space-between;font-size:11.5px;color:var(--muted);margin-bottom:5px}
.vs-steps{display:grid;grid-template-columns:repeat(5,1fr);gap:4px}
.vs-step{height:5px;border-radius:99px;background:var(--surface-2)}
.vs-step.on.live_default{background:var(--s-live_default)}
.vs-step.on.live_optin{background:var(--s-live_optin)}
.vs-step.on.testing{background:var(--s-testing)}
.vs-step.on.planned{background:var(--s-planned)}
.vs-step.on.none{background:var(--s-none)}
.vs-dossier{font-weight:600;text-decoration:none}
.vs-dossier:hover{text-decoration:underline}

/* News & Reality Checks feed */
.news-list{display:flex;flex-direction:column;gap:16px;margin-top:16px}
.news-card{
  background:var(--surface);border:1px solid var(--line);border-top:2.5px solid var(--line-strong);
  border-radius:12px;padding:20px 22px;
}
.news-card.reality_check{border-top-color:var(--s-planned)}
.news-card.protocol{border-top-color:var(--s-testing)}
.news-card.standards{border-top-color:var(--s-live_default)}
.news-meta{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px;margin-bottom:10px}
.news-tag{
  font:700 11px/1 var(--mono);text-transform:uppercase;letter-spacing:.06em;
  padding:4px 9px;border-radius:99px;border:1px solid currentColor;
}
.news-tag.reality_check{color:var(--s-planned);background:var(--s-planned-bg)}
.news-tag.protocol{color:var(--s-testing);background:var(--s-testing-bg)}
.news-tag.standards{color:var(--s-live_default);background:var(--s-live_default-bg)}
.news-date{font:500 12px/1 var(--mono);color:var(--muted)}
.news-card h2{margin:0 0 12px;font-size:19px;line-height:1.3}
.claim-grid{display:grid;grid-template-columns:1fr 1.35fr;gap:12px;margin:0 0 14px}
.claim-box,.reality-box{
  background:var(--bg-subtle);border:1px solid var(--line);border-radius:9px;padding:12px 14px;font-size:13.5px;
}
.claim-box{border-left:3px solid var(--s-none)}
.reality-box{border-left:3px solid var(--s-live_default)}
.box-kicker{
  font:700 10.5px/1.2 var(--mono);text-transform:uppercase;letter-spacing:.06em;margin-bottom:6px;
}
.claim-box .box-kicker{color:var(--s-none)}
.reality-box .box-kicker{color:var(--s-live_default)}
.news-takeaway{
  font-size:14px;color:var(--text);background:var(--surface-2);border-radius:8px;
  padding:10px 13px;margin:0 0 12px;
}
.news-foot{
  display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:10px 16px;
  padding-top:12px;border-top:1px solid var(--line);font-size:12.5px;color:var(--muted);
}
.news-chips{display:flex;flex-wrap:wrap;gap:6px;align-items:center}
.news-chip{
  font:600 11.5px/1.2 var(--mono);color:var(--text-2);background:var(--bg-subtle);
  border:1px solid var(--line);border-radius:6px;padding:3px 8px;text-decoration:none;
}
.news-chip:hover{border-color:var(--accent);color:var(--accent)}
.news-srcs{display:flex;flex-wrap:wrap;gap:8px 14px}
.news-srcs a{color:var(--muted);text-decoration:none}
.news-srcs a:hover{color:var(--accent);text-decoration:underline}

.feedback-strip{
  display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:14px 24px;
  background:var(--surface);border:1px solid var(--line);border-radius:12px;
  padding:20px 22px;margin:26px 0 22px;
}
.feedback-strip h2{margin:0 0 5px;font-size:17px}
.feedback-strip p{margin:0;color:var(--muted);font-size:13.5px;max-width:60ch}
.top-callout{
  display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:10px 18px;
  background:linear-gradient(135deg,color-mix(in srgb,var(--accent-soft) 70%,var(--surface)),var(--surface));
  border:1px solid color-mix(in srgb,var(--accent-solid) 38%,var(--line));
  border-radius:10px;padding:12px 16px;margin:14px 0 6px;font-size:13.5px;
}
.top-callout strong{color:var(--text)}
.top-callout .tc-text{color:var(--text-2);max-width:62ch}
.btn-sm{padding:6px 12px;font-size:13px;border-radius:8px}

/* Badge embed & Address format reference */
.embed-box{
  background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:18px 20px;margin:16px 0;
}
.embed-preview{
  display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:12px;
  padding:14px 16px;background:var(--bg-subtle);border:1px solid var(--line);border-radius:9px;margin:12px 0;
}
.code-block-wrap{position:relative;margin:10px 0}
.code-block-wrap pre{margin:0;padding-right:84px}
.copy-code-btn{
  position:absolute;top:10px;right:10px;background:var(--surface-2);border:1px solid var(--line-strong);
  color:var(--text-2);border-radius:7px;padding:4px 9px;font:600 11.5px/1.2 inherit;cursor:pointer;
}
.copy-code-btn:hover{border-color:var(--accent);color:var(--accent)}
.fmt-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:10px;margin:12px 0}
.fmt-kv{background:var(--bg-subtle);border:1px solid var(--line);border-radius:9px;padding:11px 13px}
.fmt-kv .k{font:600 10.5px/1.2 var(--mono);text-transform:uppercase;letter-spacing:.06em;color:var(--muted);margin-bottom:5px}
.fmt-kv .v{font-size:13.5px;color:var(--text);font-weight:600}

.check-list{list-style:none;padding:0;margin:16px 0 20px}
.check-list li{padding:5px 0 5px 22px;position:relative;color:var(--text-2);font-size:14.5px}
.check-list li::before{
  content:"✓";position:absolute;left:0;top:5px;color:var(--s-live_default);font-weight:800;
}

.chain-top{
  display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:10px;
  margin-bottom:14px;font-size:14px;
}
.chain-meta-row{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
.rank-badge{
  font:500 12px/1.2 var(--mono);color:var(--text-2);background:var(--surface);
  border:1px solid var(--line);padding:4px 10px;border-radius:99px;
}
.copy-btn{
  background:var(--surface);border:1px solid var(--line-strong);color:var(--text-2);
  border-radius:8px;padding:5px 10px;font:600 12px/1.2 inherit;cursor:pointer;
}
.copy-btn:hover{border-color:var(--accent);color:var(--accent)}
.status-hero{border-left:3px solid var(--accent-solid)}
.status-hero.live_default{border-left-color:var(--s-live_default)}
.status-hero.live_optin{border-left-color:var(--s-live_optin)}
.status-hero.testing{border-left-color:var(--s-testing)}
.status-hero.planned{border-left-color:var(--s-planned)}
.status-hero.none{border-left-color:var(--s-none)}
.status-hero.unverified{border-left-color:var(--s-unverified)}
.chain-actions{
  display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:12px;
  padding:16px 0;border-top:1px solid var(--line);margin-top:24px;
}

.facts li{margin-bottom:11px;color:var(--text-2)}
sup a{text-decoration:none;font-weight:600;padding:0 1px}
.sources{list-style:none;padding:0;margin:0}
.sources li{
  padding:10px 12px;border-bottom:1px solid var(--line);font-size:14px;border-radius:8px;
}
.sources li:last-child{border-bottom:0}
.sources li:target{background:var(--accent-soft)}
.src-badge{
  display:inline-block;font-size:10.5px;font-weight:700;text-transform:uppercase;letter-spacing:.05em;
  padding:2px 6px;border-radius:5px;margin-left:6px;vertical-align:middle;
}
.src-badge.primary{color:var(--s-testing);background:var(--s-testing-bg)}
.src-badge.secondary{color:var(--muted);background:var(--surface-2);border:1px solid var(--line)}

.pager{
  display:flex;flex-wrap:wrap;justify-content:space-between;gap:12px;
  margin-top:24px;padding-top:18px;border-top:1px solid var(--line);font-size:14px;
}
.pager a{text-decoration:none;font-weight:600}
.pager a:hover{text-decoration:underline}

.kpi-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;margin:18px 0}
.kpi{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:15px}
.kpi .num{font:700 24px/1.1 var(--mono);letter-spacing:-.02em}
.kpi .lbl{font-size:12.5px;color:var(--muted);margin-top:4px}

.firewall-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:16px;margin:16px 0}
.firewall-yes{border-top:3px solid var(--s-live_default)}
.firewall-no{border-top:3px solid var(--s-none)}

.empty-row td{text-align:center;padding:34px 16px;color:var(--muted)}
table.rules td:first-child{white-space:nowrap}
code{
  font-family:var(--mono);font-size:13px;
  background:var(--surface-2);border:1px solid var(--line);padding:1px 6px;border-radius:6px;
}
pre{
  background:var(--surface);border:1px solid var(--line);border-radius:10px;
  padding:14px 16px;overflow-x:auto;font-size:13px;line-height:1.5;
}
pre code{background:none;border:0;padding:0}

footer{
  border-top:1px solid var(--line);background:var(--bg-subtle);
  padding:32px 0 44px;color:var(--muted);font-size:13px;
}
.foot-grid{display:grid;grid-template-columns:1.3fr 1fr;gap:20px 40px;align-items:start}
.foot-brand{font-weight:700;color:var(--text);font-size:14.5px;margin-bottom:8px}
.foot-links{display:grid;grid-template-columns:1fr 1fr;gap:14px 24px}
.foot-col-title{
  font:600 11px/1.2 var(--mono);text-transform:uppercase;letter-spacing:.06em;
  color:var(--text-2);margin-bottom:8px;
}
.foot-col a{display:block;color:var(--muted);text-decoration:none;padding:3px 0;font-size:13px}
.foot-col a:hover{color:var(--text)}

@media (max-width:900px){
  .hero-head{align-items:flex-start}
  .stage-tiles{grid-template-columns:repeat(3,minmax(0,1fr))}
  .controls{grid-template-columns:1fr 1fr}
  .search-wrap{grid-column:1 / -1}
  .alerts-box,.foot-grid{grid-template-columns:1fr}
  .vs-row{grid-template-columns:140px 1fr 1fr}
}
@media (max-width:760px){
  .wrap{padding:0 16px}
  header.site{position:static}
  header.site .wrap{padding-top:10px;padding-bottom:10px;gap:8px 12px}
  nav.main-nav{gap:2px 4px}
  nav.main-nav a{font-size:13px;padding:4px 7px}
  main{padding:18px 0 48px}
  .stage-tiles{grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}
  .stage-tile{padding:9px 11px}
  .stage-tile .st-num{font-size:19px}
  .controls{grid-template-columns:1fr}
  .claim-grid{grid-template-columns:1fr}
  .cmp-pickers{grid-template-columns:1fr;gap:8px}
  .swap-btn{width:100%;height:34px}
  .vs-row{grid-template-columns:1fr 1fr}
  .vs-label{grid-column:1 / -1;border-right:0;border-bottom:1px solid var(--line);background:var(--bg-subtle);padding:8px 14px}
  .vs-head .vs-label{display:none}
  .vs-cell{padding:12px 13px;font-size:13.5px}
  .vs-head .vs-cell{padding:14px 13px}
  .vs-name{font-size:17px}

  /* Responsive Card View for Tracker Table: zero horizontal scroll, zero clipped chips */
  .tracker-wrap{border:0;background:transparent;overflow:visible}
  #tracker-table,#tracker-table tbody{display:block;width:100%}
  #tracker-table thead{display:none}
  #tracker-table tbody tr[data-id]{
    display:grid;grid-template-columns:1fr auto;gap:8px 12px;
    background:var(--surface);border:1px solid var(--line);border-radius:12px;
    padding:14px;margin-bottom:10px;
  }
  #tracker-table tbody tr[data-id]:hover{border-color:var(--line-strong);background:var(--surface-hover)}
  #tracker-table tbody tr[data-id] td{border:0;padding:0;min-width:0}
  #tracker-table tbody tr[data-id] .col-rank{display:none}
  #tracker-table tbody tr[data-id] .col-net{grid-column:1;grid-row:1}
  #tracker-table tbody tr[data-id] .rank-inline{display:inline}
  #tracker-table tbody tr[data-id] .col-status{grid-column:2;grid-row:1;align-self:start}
  #tracker-table tbody tr[data-id] .col-schemes{grid-column:1 / -1;grid-row:2}
  #tracker-table tbody tr[data-id] .col-summary{grid-column:1 / -1;grid-row:3;font-size:13.5px}
  #tracker-table tbody tr[data-id] .col-checked{
    grid-column:1 / -1;grid-row:4;display:flex;justify-content:space-between;align-items:center;
    padding-top:8px;border-top:1px solid var(--line);font-size:12px;color:var(--muted);
  }
  #tracker-table tbody tr[data-id] .src-mini{display:inline;margin-top:0}
  #tracker-table tbody tr#tracker-empty{display:block;background:var(--surface);border:1px solid var(--line);border-radius:12px}
  #tracker-table tbody tr#tracker-empty td{display:block;border:0}
}
"""

THEME_INIT_JS = (
    "<script>(function(){try{var t=localStorage.getItem('qcr_theme');"
    "if(t==='light'||t==='dark'){document.documentElement.setAttribute('data-theme',t);}"
    "}catch(e){}})();</script>"
)

SITE_JS = """
<script>
(function(){
  var btn = document.getElementById('theme-toggle');
  function syncThemeLabel(){
    if(!btn) return;
    var cur = document.documentElement.getAttribute('data-theme') || 'dark';
    btn.textContent = cur === 'light' ? 'Dark' : 'Light';
    btn.setAttribute('aria-label', cur === 'light' ? 'Switch to dark theme' : 'Switch to light theme');
  }
  syncThemeLabel();
  if(btn){
    btn.addEventListener('click', function(){
      var cur = document.documentElement.getAttribute('data-theme') || 'dark';
      var next = cur === 'light' ? 'dark' : 'light';
      document.documentElement.setAttribute('data-theme', next);
      try{ localStorage.setItem('qcr_theme', next); }catch(e){}
      syncThemeLabel();
    });
  }

  var copyBtn = document.getElementById('copy-page-link');
  if(copyBtn){
    copyBtn.addEventListener('click', function(){
      if(navigator.clipboard){
        navigator.clipboard.writeText(window.location.href).then(function(){
          var old = copyBtn.textContent;
          copyBtn.textContent = 'Copied link';
          setTimeout(function(){ copyBtn.textContent = old; }, 1800);
        });
      }
    });
  }

  document.querySelectorAll('form[data-mailto-fallback]').forEach(function(form){
    form.addEventListener('submit', function(ev){
      ev.preventDefault();
      var inp = form.querySelector('input[type="email"]');
      var email = inp ? inp.value.trim() : '';
      var to = form.getAttribute('data-mailto-fallback');
      var ctx = form.getAttribute('data-mailto-context') || 'All tracked networks';
      var subject = encodeURIComponent('Subscribe to Quantum Crypto Readiness status alerts');
      var body = encodeURIComponent(
        'Please add my email to Quantum Crypto Readiness status-change alerts.\\n\\n' +
        'Email: ' + (email || '(reply address)') + '\\n' +
        'Interest: ' + ctx + '\\n'
      );
      window.location.href = 'mailto:' + to + '?subject=' + subject + '&body=' + body;
    });
  });

  var table = document.getElementById('tracker-table');
  if(!table) return;

  var tbody = table.querySelector('tbody');
  var rows = Array.prototype.slice.call(tbody.querySelectorAll('tr[data-id]'));
  var emptyRow = document.getElementById('tracker-empty');
  var pills = Array.prototype.slice.call(document.querySelectorAll('.stage-tile,.filter-pill'));
  var searchEl = document.getElementById('tracker-search');
  var clearEl = document.getElementById('search-clear');
  var schemeEl = document.getElementById('scheme-filter');
  var sortEl = document.getElementById('tracker-sort');
  var countEl = document.getElementById('results-count');
  var resetEl = document.getElementById('reset-filters');
  var headers = Array.prototype.slice.call(table.querySelectorAll('th.sortable'));

  var state = { status: 'all', q: '', scheme: 'all', sort: 'rank', dir: 'asc' };

  function apply(){
    var q = state.q.trim().toLowerCase();
    var visible = [];
    rows.forEach(function(r){
      var matchStatus = state.status === 'all' || r.dataset.status === state.status;
      var matchScheme = state.scheme === 'all' ||
        (state.scheme === 'pq' && r.dataset.hasPq === '1') ||
        (state.scheme === 'vuln' && r.dataset.hasPq === '0');
      var matchQ = !q || r.dataset.search.indexOf(q) !== -1;
      var show = matchStatus && matchScheme && matchQ;
      r.style.display = show ? '' : 'none';
      if(show) visible.push(r);
    });

    visible.sort(function(a, b){
      var av, bv;
      if(state.sort === 'rank'){ av = +a.dataset.rank; bv = +b.dataset.rank; }
      else if(state.sort === 'status'){ av = +a.dataset.statusOrder; bv = +b.dataset.statusOrder; }
      else if(state.sort === 'sources'){ av = +a.dataset.sources; bv = +b.dataset.sources; }
      else if(state.sort === 'checked'){ av = a.dataset.checked; bv = b.dataset.checked; }
      else { av = a.dataset.name; bv = b.dataset.name; }
      var cmp = av < bv ? -1 : (av > bv ? 1 : (+a.dataset.rank - +b.dataset.rank));
      return state.dir === 'desc' ? -cmp : cmp;
    });
    visible.forEach(function(r){ tbody.appendChild(r); });
    if(emptyRow){
      tbody.appendChild(emptyRow);
      emptyRow.style.display = visible.length ? 'none' : '';
    }
    if(countEl){
      countEl.textContent = 'Showing ' + visible.length + ' of ' + rows.length + ' networks';
    }
    var filtered = state.status !== 'all' || !!q || state.scheme !== 'all' || state.sort !== 'rank' || state.dir !== 'asc';
    if(resetEl) resetEl.classList.toggle('show', filtered);
    if(clearEl) clearEl.classList.toggle('show', !!q);
    headers.forEach(function(h){
      if(h.dataset.sort === state.sort) h.setAttribute('data-dir', state.dir);
      else h.removeAttribute('data-dir');
    });
  }

  pills.forEach(function(p){
    p.addEventListener('click', function(){
      var next = p.dataset.status;
      state.status = (state.status === next && next !== 'all') ? 'all' : next;
      pills.forEach(function(x){
        var act = x.dataset.status === state.status;
        x.classList.toggle('active', act);
        x.setAttribute('aria-pressed', act ? 'true' : 'false');
      });
      apply();
    });
  });

  if(searchEl){
    searchEl.addEventListener('input', function(){ state.q = searchEl.value; apply(); });
  }
  if(clearEl){
    clearEl.addEventListener('click', function(){ searchEl.value = ''; state.q = ''; searchEl.focus(); apply(); });
  }
  if(schemeEl){
    schemeEl.addEventListener('change', function(){ state.scheme = schemeEl.value; apply(); });
  }
  if(sortEl){
    sortEl.addEventListener('change', function(){
      var val = sortEl.value;
      if(val === 'sources'){ state.sort = 'sources'; state.dir = 'desc'; }
      else if(val === 'checked'){ state.sort = 'checked'; state.dir = 'desc'; }
      else { state.sort = val; state.dir = 'asc'; }
      apply();
    });
  }
  headers.forEach(function(h){
    h.addEventListener('click', function(){
      var s = h.dataset.sort;
      if(state.sort === s) state.dir = state.dir === 'asc' ? 'desc' : 'asc';
      else { state.sort = s; state.dir = (s === 'sources' || s === 'checked') ? 'desc' : 'asc'; }
      if(sortEl) sortEl.value = s;
      apply();
    });
  });

  function resetAll(){
    state = { status: 'all', q: '', scheme: 'all', sort: 'rank', dir: 'asc' };
    if(searchEl) searchEl.value = '';
    if(schemeEl) schemeEl.value = 'all';
    if(sortEl) sortEl.value = 'rank';
    pills.forEach(function(x){
      var act = x.dataset.status === 'all';
      x.classList.toggle('active', act);
      x.setAttribute('aria-pressed', act ? 'true' : 'false');
    });
    apply();
  }
  if(resetEl) resetEl.addEventListener('click', resetAll);
  var emptyReset = document.getElementById('empty-reset');
  if(emptyReset) emptyReset.addEventListener('click', resetAll);

  rows.forEach(function(r){
    var href = r.getAttribute('data-href');
    if(!href) return;
    r.addEventListener('click', function(ev){
      if(ev.target.closest('a,button,input,select')) return;
      window.location.href = href;
    });
  });

  apply();
})();
</script>
"""


def load_config():
    with open(ROOT / "config.json", encoding="utf-8") as f:
        return json.load(f)


def load_volume_order():
    """data/volume.json: {"as_of": "YYYY-MM-DD", "source": "...", "order": [chain ids, highest volume first]}"""
    p = ROOT / "data" / "volume.json"
    if not p.exists():
        return None
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def short_scheme_label(name):
    low = name.lower()
    if "falcon-1024" in low:
        return "Falcon-1024"
    if "falcon-512" in low:
        return "Falcon-512"
    if "ml-dsa-65" in low:
        return "ML-DSA-65"
    if "ml-dsa-44" in low:
        return "ML-DSA-44"
    if "xmss" in low:
        return "XMSS"
    if "winternitz" in low:
        return "Winternitz OTS"
    if "redpallas" in low:
        return "RedPallas / ECDSA"
    if "sr25519" in low:
        return "sr25519 / Ed25519"
    if "threshold" in low and "elliptic" in low:
        return "Threshold ECC"
    if "bls" in low and "ecdsa" in low:
        return "ECDSA / Schnorr / BLS"
    if "bls" in low and "ed25519" in low:
        return "Ed25519 / ECC / BLS"
    if "ecdsa" in low and "stark" in low:
        return "ECDSA (Stark)"
    if "ecdsa" in low:
        return "ECDSA"
    if "schnorr" in low:
        return "Schnorr"
    if "ed25519" in low:
        return "Ed25519"
    if "secp256k1" in low:
        return "secp256k1"
    if "elliptic-curve" in low:
        return "Elliptic-curve"
    return name.split("(")[0].split(",")[0].strip()[:22]


def compute_stats(chains):
    total_sources = sum(len(c["sources"]) for c in chains.values())
    primary_sources = sum(1 for c in chains.values() for s in c["sources"] if s["type"] == "primary")
    total_facts = sum(len(c["facts"]) for c in chains.values())
    counts = {s: sum(1 for c in chains.values() if c["status"] == s) for s in STATUSES}
    pq_chains = sum(1 for c in chains.values() if any(not s["quantum_vulnerable"] for s in c["signature_schemes"]))
    dates = [c["last_checked"] for c in chains.values() if c.get("last_checked")]
    last_updated = max(dates) if dates else dt.date.today().isoformat()
    return {
        "chain_count": len(chains),
        "source_count": total_sources,
        "primary_source_count": primary_sources,
        "fact_count": total_facts,
        "live_total_count": counts["live_default"] + counts["live_optin"],
        "pq_scheme_chain_count": pq_chains,
        "last_updated": last_updated,
        "counts": counts,
    }


def mailto_url(addr, subject, body=""):
    q = urllib.parse.urlencode({"subject": subject, "body": body}, quote_via=urllib.parse.quote)
    return f"mailto:{addr}?{q}"


def load_news():
    p = ROOT / "data" / "news.json"
    if not p.exists():
        return []
    with open(p, encoding="utf-8") as f:
        items = json.load(f)
    items.sort(key=lambda x: x.get("date", ""), reverse=True)
    return items


def top_request_bar(cfg):
    ask_href = mailto_url(
        cfg["contact_email"],
        "Interest: Newsletter or Business / AI Agent Tool — Quantum Crypto Readiness",
        "Hi,\n\nI'm interested in:\n[ ] A monthly Quantum Crypto Readiness email newsletter\n[ ] A data feed / MCP server / API for my business or AI agent\n[ ] A custom feature or coverage request:\n\nDetails:\n",
    )
    return (
        '<div class="top-callout" role="region" aria-label="Request a newsletter or data tool">'
        '<div class="tc-text"><strong>Want a newsletter—or a data tool for your business or AI agent?</strong> Embed our live badges, connect via JSON/MCP, or tell us what to build next.</div>'
        f'<div class="btn-row" style="margin-top:0"><a class="btn btn-sm" href="{e(ask_href)}">Let us know</a>'
        f'<a class="btn btn-secondary btn-sm" href="developers.html">API, Badges &amp; MCP</a></div></div>'
    )


def feedback_strip(cfg, depth=0):
    up = "../" * depth
    ask_href = mailto_url(
        cfg["contact_email"],
        "Interest: Newsletter or Business / AI Agent Tool — Quantum Crypto Readiness",
        "Hi,\n\nI'm interested in:\n[ ] A monthly Quantum Crypto Readiness email newsletter\n[ ] A data feed / MCP server / API for my business or AI agent\n[ ] Other feedback / feature request:\n\nDetails:\n",
    )
    return (
        '<section id="request-tool" class="feedback-strip" aria-label="Newsletter and business tool interest">'
        '<div><h2>Interested in a newsletter—or a tool for your business or AI agent?</h2>'
        '<p>Everything here is free via the web, embeddable SVG badges, RSS, JSON API, and MCP. If you would like a monthly email digest or custom monitoring, let us know and we will build it.</p></div>'
        f'<div class="btn-row" style="margin-top:0"><a class="btn" href="{e(ask_href)}">Let us know</a>'
        f'<a class="btn btn-secondary" href="{up}developers.html">API, Badges &amp; MCP</a>'
        f'<a class="btn btn-secondary" href="{up}feed.xml">RSS</a></div></section>'
    )


def alerts_widget(cfg, depth=0, context="All 30 tracked networks"):
    return feedback_strip(cfg, depth=depth)


def fill(text, cfg, stats):
    contact = cfg["contact_email"]
    nl_url = (cfg.get("newsletter_url") or "").strip()
    m_price = cfg.get("newsletter_monthly_price", "$5/mo")
    a_price = cfg.get("newsletter_annual_price", "$49/yr")
    nl_free = nl_url if nl_url.startswith("https://") else mailto_url(
        contact,
        "Subscribe to Quantum Crypto Briefing (Free)",
        "Hi,\n\nPlease add me to the free monthly Quantum Crypto Briefing newsletter.\n",
    )
    nl_paid = nl_url if nl_url.startswith("https://") else mailto_url(
        contact,
        f"Subscribe to Quantum Crypto Briefing — Pro Alerts ({m_price})",
        f"Hi,\n\nI would like to join Pro Alerts & Full Archive ({m_price} or {a_price}). Please send me the subscription link when ready.\n",
    )
    sponsor_url = mailto_url(
        contact,
        "Sponsorship Inquiry — Quantum Crypto Readiness",
        "Hi,\n\nI'm reaching out regarding sponsoring Quantum Crypto Readiness.\n\nCompany:\nCategory (security audit / PQC / hardware wallet / custody / other):\n",
    )
    tokens = {k: e(str(v)) for k, v in cfg.items()}
    tokens.update({
        "chain_count": str(stats["chain_count"]),
        "source_count": str(stats["source_count"]),
        "primary_source_count": str(stats["primary_source_count"]),
        "fact_count": str(stats["fact_count"]),
        "live_total_count": str(stats["live_total_count"]),
        "pq_scheme_chain_count": str(stats["pq_scheme_chain_count"]),
        "last_updated": e(stats["last_updated"]),
        "newsletter_monthly_price": e(m_price),
        "newsletter_annual_price": e(a_price),
        "newsletter_free_href": e(nl_free),
        "newsletter_paid_href": e(nl_paid),
        "sponsor_inquiry_href": e(sponsor_url),
        "sponsor_slots_open": e(cfg.get("sponsor_slots_open", "Q1 2027")),
    })
    for k, v in tokens.items():
        text = text.replace("{{" + k + "}}", v)
    text = text.replace("{{alerts_widget}}", alerts_widget(cfg, depth=0))
    return text


def verify_tag(cfg):
    token = (cfg.get("google_site_verification") or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]{10,100}", token):
        return ""
    return f'<meta name="google-site-verification" content="{token}">'


def layout(title, body, cfg, depth=0, preview=False, description=None, rel_url="index.html", active_nav="", json_ld=None):
    up = "../" * depth
    desc = description or cfg["tagline"]
    base = cfg.get("site_url", "").rstrip("/")
    canonical = f"{base}/{rel_url}" if base.startswith("https://") else ""
    og_image = f"{base}/og-card.jpg" if base.startswith("https://") else ""

    def nav_link(href, label, key, extra_cls=""):
        cur = ' aria-current="page"' if active_nav == key else ""
        cls = f' class="{extra_cls}"' if extra_cls else ""
        return f'<a href="{up}{href}"{cls}{cur}>{e(label)}</a>'

    nav = "".join([
        nav_link("index.html", "Tracker", "index"),
        nav_link("compare.html", "Compare", "compare"),
        nav_link("news.html", "News & Facts", "news"),
        nav_link("guide.html", "Guide", "guide"),
        nav_link("methodology.html", "How we rate", "methodology"),
        nav_link("changelog.html", "Changes", "changelog"),
        '<button id="theme-toggle" class="theme-btn" type="button" title="Toggle color theme">Light</button>',
    ])

    banner = (
        '<div class="notice"><strong>Preview build.</strong> Placeholders in config.json are not filled in yet. '
        'Do not publish this version.</div>'
    ) if preview else ""

    foot_explore = [
        ("index.html", "Tracker"),
        ("compare.html", "Compare Networks"),
        ("news.html", "News & Reality Checks"),
        ("guide.html", "Exposure Guide"),
        ("developers.html", "API, Badges & MCP"),
        ("methodology.html", "How we rate"),
        ("changelog.html", "Change log"),
    ]
    foot_project = [
        ("sponsor.html", "Sponsor"),
        ("corrections.html", "Corrections"),
        ("disclaimer.html", "Disclaimer"),
        ("terms.html", "Terms of Use"),
        ("privacy.html", "Privacy Policy"),
        ("feed.xml", "RSS Feed"),
        ("api/v1/summary.json", "Public JSON"),
        ("llms.txt", "llms.txt (AI / Agents)"),
    ]
    x_handle = (cfg.get("x_handle") or "").lstrip("@").strip()
    x_link = f'<a href="https://x.com/{e(x_handle)}" target="_blank" rel="noopener">X (@{e(x_handle)})</a>' if x_handle else ""
    explore_html = "".join(f'<a href="{up}{href}">{e(lbl)}</a>' for href, lbl in foot_explore)
    project_html = "".join(f'<a href="{up}{href}">{e(lbl)}</a>' for href, lbl in foot_project) + x_link + f'<a href="{e(cfg["corrections_url"])}">Report an error</a>'

    seo_tags = []
    if canonical:
        seo_tags.append(f'<link rel="canonical" href="{e(canonical)}">')
        seo_tags.append(f'<meta property="og:url" content="{e(canonical)}">')
    seo_tags.extend([
        f'<meta property="og:site_name" content="{e(cfg["site_name"])}">',
        f'<meta property="og:title" content="{e(title)}">',
        f'<meta property="og:description" content="{e(desc)}">',
        '<meta property="og:type" content="website">',
        '<meta name="twitter:card" content="summary_large_image">',
        f'<meta name="twitter:title" content="{e(title)}">',
        f'<meta name="twitter:description" content="{e(desc)}">',
    ])
    if x_handle:
        seo_tags.append(f'<meta name="twitter:site" content="@{e(x_handle)}">')
        seo_tags.append(f'<meta name="twitter:creator" content="@{e(x_handle)}">')
    if og_image and (ROOT / "static" / "og-card.jpg").exists():
        seo_tags.append(f'<meta property="og:image" content="{e(og_image)}">')
        seo_tags.append(f'<meta name="twitter:image" content="{e(og_image)}">')
    ld_html = f'<script type="application/ld+json">{json.dumps(json_ld)}</script>' if json_ld else ""

    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title><meta name="description" content="{e(desc)}">
<link rel="icon" type="image/svg+xml" href="{up}favicon.svg">
<link rel="alternate" type="application/rss+xml" title="{e(cfg['site_name'])} — Changes" href="{up}feed.xml">
{''.join(seo_tags)}{verify_tag(cfg)}{THEME_INIT_JS}
<link rel="stylesheet" href="{up}styles.css">{ld_html}{cfg.get('analytics_snippet') or ''}</head>
<body><header class="site"><div class="wrap"><a class="brand" href="{up}index.html">{BRAND_SVG}<span>{e(cfg['site_name'])}</span></a><nav class="main-nav" aria-label="Main navigation">{nav}</nav></div></header>
<main><div class="wrap">{banner}{body}</div></main>
<footer><div class="wrap foot-grid">
<div>
  <div class="foot-brand">{e(cfg['site_name'])}</div>
  <p><strong>Educational information only. Not financial, investment, legal, or security advice.</strong> Ratings describe public technical information about transaction signatures only, not the value, safety, or legitimacy of any asset. Research is AI-assisted and may contain errors; check the cited sources.</p>
  <p style="margin-bottom:0">Not affiliated with any project listed. Names are trademarks of their respective owners. Rated networks cannot sponsor this site.</p>
</div>
<div class="foot-links">
  <div class="foot-col"><div class="foot-col-title">Explore</div>{explore_html}</div>
  <div class="foot-col"><div class="foot-col-title">Project &amp; Legal</div>{project_html}</div>
</div>
</div></footer>{SITE_JS}</body></html>"""


def pill(status):
    return f'<span class="pill {status}">{e(STATUS_LABELS[status])}</span>'


def ordered_chains(chains, vol):
    if vol:
        rank = {cid: i for i, cid in enumerate(vol["order"])}
        ordered = sorted(chains.values(), key=lambda c: (rank.get(c["id"], len(rank)), c["name"].lower()))
    else:
        ordered = sorted(chains.values(), key=lambda c: (STATUS_ORDER[c["status"]], c["name"].lower()))
    return ordered


def build_index(chains, vol, stats, cfg, preview):
    ordered = ordered_chains(chains, vol)
    if vol:
        order_note = (
            f'Networks are listed by 30-day average daily trading volume, highest first '
            f'(volume data from <a href="https://www.coingecko.com" rel="nofollow noopener">CoinGecko</a>, as of {e(vol["as_of"])}). '
            'The order is for easy browsing only; it is not a ranking of quality, safety, or investment merit.'
        )
    else:
        order_note = ""

    step_map = {"none": 1, "unverified": 1, "planned": 2, "testing": 3, "live_optin": 4, "live_default": 5}
    rows = []
    for idx, c in enumerate(ordered, 1):
        schemes = c.get("signature_schemes", [])
        has_pq = any(not s["quantum_vulnerable"] for s in schemes)
        stage = step_map.get(c["status"], 1)
        mini_steps = "".join(
            f'<div class="mini-step{" on " + e(c["status"]) if n <= stage else ""}"></div>'
            for n in range(1, 6)
        )
        sym = c["symbol"][:4]
        icon_cls = "net-icon pq" if c["status"] in ("live_default", "live_optin") else "net-icon"
        scheme_chips = []
        seen = set()
        for s in schemes:
            lbl = short_scheme_label(s["name"])
            key = (lbl, s["quantum_vulnerable"])
            if key in seen:
                continue
            seen.add(key)
            cls = "scheme-tag pq" if not s["quantum_vulnerable"] else "scheme-tag"
            prefix = "PQ · " if not s["quantum_vulnerable"] else ""
            scheme_chips.append(f'<span class="{cls}" title="{e(s["name"])}">{prefix}{e(lbl)}</span>')
        schemes_cell = f'<div class="scheme-list">{"".join(scheme_chips)}</div>' if scheme_chips else '<span class="muted">-</span>'
        src_count = len(c.get("sources", []))
        src_word = "source" if src_count == 1 else "sources"
        search_blob = " ".join([
            c["name"], c["symbol"], c["id"], STATUS_LABELS[c["status"]],
            c["status_summary"], " ".join(s["name"] for s in schemes),
        ]).lower()
        rows.append(
            f'<tr data-id="{e(c["id"])}" data-href="chains/{e(c["id"])}.html" data-rank="{idx}" data-name="{e(c["name"].lower())}" '
            f'data-status="{e(c["status"])}" data-status-order="{STATUS_ORDER[c["status"]]}" '
            f'data-has-pq="{1 if has_pq else 0}" data-sources="{src_count}" '
            f'data-checked="{e(c["last_checked"] or "")}" data-search="{e(search_blob)}">'
            f'<td class="col-rank">{idx}</td>'
            f'<td class="col-net"><div class="net-cell"><span class="{icon_cls}" aria-hidden="true">{e(sym)}</span>'
            f'<div><a href="chains/{e(c["id"])}.html">{e(c["name"])}<span class="arrow" aria-hidden="true">&rarr;</span></a>'
            f'<br><span class="ticker">{e(c["symbol"])}</span><span class="rank-inline">#{idx} vol</span></div></div></td>'
            f'<td class="col-status">{pill(c["status"])}<div class="mini-steps" title="Stage {stage} of 5" aria-hidden="true">{mini_steps}</div></td>'
            f'<td class="col-schemes">{schemes_cell}</td>'
            f'<td class="col-summary">{e(c["status_summary"])}</td>'
            f'<td class="col-checked"><span>{e(c["last_checked"] or "-")}</span><span class="src-mini">{src_count} {src_word}</span></td>'
            f'</tr>'
        )

    counts = stats["counts"]
    total = max(stats["chain_count"], 1)
    vuln_default = stats["chain_count"] - counts["live_default"]
    tile_labels = {
        "live_default": "Live by default",
        "live_optin": "Live, opt-in",
        "testing": "Testing",
        "planned": "Planned",
        "none": "No public plan",
    }
    stage_tiles = []
    for s in ("live_default", "live_optin", "testing", "planned", "none"):
        pct = round(counts[s] / total * 100)
        stage_tiles.append(
            f'<button type="button" class="stage-tile {s}" data-status="{s}" aria-pressed="false">'
            f'<div class="st-top"><span class="st-num">{counts[s]}</span><span class="st-pct">{pct}%</span></div>'
            f'<span class="st-lbl">{e(tile_labels[s])}</span></button>'
        )

    body = f"""<section class="hero-head" aria-label="Overview">
  <div class="hero-copy">
    <div class="eyebrow"><span class="dot"></span><span class="eyebrow-txt">Updated {e(stats['last_updated'])} &middot; {stats['chain_count']} networks &middot; {stats['source_count']} cited sources ({stats['primary_source_count']} primary)</span></div>
    <h1>Blockchain Quantum Readiness</h1>
    <p class="lead">Post-quantum transaction signature status across the top {stats['chain_count']} networks. Zero paid ratings. <a href="methodology.html">How we rate</a>.</p>
  </div>
  <div class="hero-actions">
    <a class="btn btn-secondary" href="compare.html">Compare 2 Networks</a>
    <a class="btn btn-secondary" href="developers.html">API &amp; Badges</a>
  </div>
</section>

<section class="deck" aria-label="Status overview and filters">
  <div class="stage-tiles" role="group" aria-label="Filter by readiness status">{''.join(stage_tiles)}</div>
  <div class="controls" aria-label="Search and sort controls">
    <div class="search-wrap">
      <input id="tracker-search" class="search-input" type="search" placeholder="Search network, ticker, or signature scheme (Bitcoin, XMSS, Falcon)..." aria-label="Search networks">
      <button id="search-clear" class="search-clear" type="button" aria-label="Clear search">&times;</button>
    </div>
    <select id="scheme-filter" class="select-input" aria-label="Filter by signature type">
      <option value="all">All signature types</option>
      <option value="pq">Has post-quantum scheme ({stats['pq_scheme_chain_count']})</option>
      <option value="vuln">Classical signatures only ({stats['chain_count'] - stats['pq_scheme_chain_count']})</option>
    </select>
    <select id="tracker-sort" class="select-input" aria-label="Sort networks">
      <option value="rank">Sort: 30d trading volume</option>
      <option value="status">Sort: Most ready first</option>
      <option value="name">Sort: Network name (A–Z)</option>
      <option value="sources">Sort: Most sources cited</option>
      <option value="checked">Sort: Last checked</option>
    </select>
  </div>
  <div class="results-meta">
    <span id="results-count">Showing {stats['chain_count']} of {stats['chain_count']} networks</span>
    <button id="reset-filters" class="reset-btn" type="button">Clear filter</button>
  </div>
</section>

<div class="table-scroll tracker-wrap">
  <table id="tracker-table">
    <thead>
      <tr>
        <th class="sortable th-rank" data-sort="rank" title="Ordered by 30-day average daily trading volume (CoinGecko)">Vol</th>
        <th class="sortable" data-sort="name">Network</th>
        <th class="sortable" data-sort="status">Status</th>
        <th>Signatures</th>
        <th>Summary</th>
        <th class="sortable" data-sort="checked">Checked</th>
      </tr>
    </thead>
    <tbody>
      {''.join(rows)}
      <tr id="tracker-empty" class="empty-row" style="display:none"><td colspan="6">No networks match your current filters. <button id="empty-reset" class="reset-btn show" type="button">Reset filters</button></td></tr>
    </tbody>
  </table>
</div>

<p class="muted" style="margin-top:14px;font-size:13.5px">{order_note} Statuses describe transaction signatures only. See the <a href="disclaimer.html">Disclaimer</a>.</p>

{alerts_widget(cfg, depth=0)}

<section aria-label="Frequently asked questions">
  <h2>Quick answers</h2>
  <div class="faq-list">
    <details class="faq-item" open>
      <summary>Which blockchains are quantum resistant by default today?</summary>
      <p>As of {e(stats['last_updated'])}, only <strong>Quantum Resistant Ledger (QRL)</strong> uses post-quantum signatures (XMSS) by default across all ordinary mainnet transactions. Three additional tracked networks—<strong>NEAR Protocol</strong> (ML-DSA-65), <strong>Algorand</strong> (Falcon-1024), and <strong>Starknet</strong> (Falcon-512)—offer opt-in post-quantum accounts on mainnet.</p>
    </details>
    <details class="faq-item">
      <summary>Are Bitcoin and Ethereum quantum resistant?</summary>
      <p>Not yet. Both <a href="chains/bitcoin.html">Bitcoin</a> (ECDSA and Schnorr on secp256k1) and <a href="chains/ethereum.html">Ethereum</a> (ECDSA on secp256k1) currently rely on elliptic-curve transaction signatures and are rated <strong>Planned</strong> based on public draft proposals (such as BIP-360/361) and official roadmap items.</p>
    </details>
    <details class="faq-item">
      <summary>How are these ratings verified?</summary>
      <p>Every factual claim links directly to public sources ({stats['source_count']} total references, including {stats['primary_source_count']} primary docs, code repositories, and formal proposals). See <a href="methodology.html">How we rate</a> for full criteria.</p>
    </details>
  </div>
</section>"""

    base = cfg.get("site_url", "").rstrip("/")
    json_ld = [
        {
            "@context": "https://schema.org",
            "@type": "Dataset",
            "name": cfg["site_name"],
            "description": cfg["tagline"],
            "url": f"{base}/index.html" if base else "",
            "dateModified": stats["last_updated"],
            "isAccessibleForFree": True,
            "distribution": [
                {
                    "@type": "DataDownload",
                    "encodingFormat": "application/json",
                    "contentUrl": f"{base}/api/v1/summary.json" if base else "api/v1/summary.json",
                }
            ],
        },
        {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {
                    "@type": "Question",
                    "name": "Which blockchains are quantum resistant by default today?",
                    "acceptedAnswer": {
                        "@type": "Answer",
                        "text": f"As of {stats['last_updated']}, Quantum Resistant Ledger (QRL) uses post-quantum signatures (XMSS) by default for all mainnet transactions, while NEAR Protocol (ML-DSA-65), Algorand (Falcon-1024), and Starknet (Falcon-512) offer opt-in post-quantum accounts on mainnet.",
                    },
                },
                {
                    "@type": "Question",
                    "name": "Are Bitcoin and Ethereum quantum resistant?",
                    "acceptedAnswer": {
                        "@type": "Answer",
                        "text": "Not yet. Both Bitcoin and Ethereum currently use quantum-vulnerable elliptic-curve transaction signatures and are rated Planned based on public draft proposals and roadmaps.",
                    },
                },
            ],
        },
    ]
    return layout(
        f"Quantum-Resistant Blockchains Tracker (Top {stats['chain_count']}) | {cfg['site_name']}",
        body, cfg, 0, preview,
        description=f"{vuln_default} of {stats['chain_count']} top blockchains still rely on quantum-vulnerable signatures by default. Primary-sourced post-quantum readiness tracker for Bitcoin, Ethereum, Solana, QRL, and 26 more networks.",
        rel_url="index.html", active_nav="index", json_ld=json_ld
    )


def build_chain(c, rank_pos, prev_c, next_c, cfg, preview):
    src_num = {s["id"]: i + 1 for i, s in enumerate(c["sources"])}
    primaries = sum(1 for s in c["sources"] if s["type"] == "primary")
    secondaries = len(c["sources"]) - primaries

    def refs(ids):
        return "".join(f'<sup><a href="#src-{src_num[i]}">[{src_num[i]}]</a></sup>' for i in ids if i in src_num)

    schemes = "".join(
        f'<tr><td>{e(s["name"])}{refs(s.get("sources", []))}</td>'
        f'<td><span class="{"vuln-yes" if s["quantum_vulnerable"] else "vuln-no"}">'
        f'{"Yes — Quantum-vulnerable" if s["quantum_vulnerable"] else "No — Post-quantum"}</span></td></tr>'
        for s in c["signature_schemes"]
    )
    schemes_html = (
        f'<h2>Signature schemes</h2><div class="table-scroll"><table><thead><tr><th>Scheme</th>'
        f'<th>Considered vulnerable to quantum attack?</th></tr></thead><tbody>{schemes}</tbody></table></div>'
    ) if schemes else ""

    facts = "".join(f"<li>{e(f['text'])}{refs(f['sources'])}</li>" for f in c["facts"])
    facts_html = f'<h2>Key facts</h2><ul class="facts">{facts}</ul>' if facts else ""

    sources = "".join(
        f'<li id="src-{i + 1}"><strong>[{i + 1}]</strong> '
        f'<a href="{e(s["url"])}" rel="nofollow noopener noreferrer" target="_blank">{e(s["title"])}</a>, '
        f'{e(s["publisher"])} <span class="src-badge {e(s["type"])}">{e(s["type"])}</span> '
        f'<span class="muted">accessed {e(s["accessed"])}</span></li>'
        for i, s in enumerate(c["sources"])
    )
    sources_html = f'<h2>Sources</h2><div class="card" style="padding:6px 14px"><ol class="sources">{sources}</ol></div>' if sources else ""

    log = "".join(f"<li><strong>{e(x['date'])}</strong>: {e(x['change'])}</li>" for x in reversed(c["changelog"]))
    log_html = f"<h2>Change log</h2><ul>{log}</ul>" if log else ""

    rank_badge = f'<span class="rank-badge">#{rank_pos} by 30d trading volume</span>' if rank_pos else ""
    pager_left = f'<a href="{e(prev_c["id"])}.html">&larr; {e(prev_c["name"])} ({e(prev_c["symbol"])})</a>' if prev_c else "<span></span>"
    pager_right = f'<a href="{e(next_c["id"])}.html">{e(next_c["name"])} ({e(next_c["symbol"])}) &rarr;</a>' if next_c else "<span></span>"

    other_id = "bitcoin" if c["id"] == "qrl" else "qrl"
    cmp_ids = f"{c['id']},{other_id}"
    body = f"""<div class="wrap-narrow">
<div class="chain-top">
  <a href="../index.html">&larr; All networks</a>
  <div class="chain-meta-row">{rank_badge}<button id="copy-page-link" class="copy-btn" type="button">Copy link</button></div>
</div>
<h1>{e(c['name'])} <span class="muted" style="font-weight:500">{e(c['symbol'])}</span></h1>
<div class="card status-hero {e(c['status'])}">
  <p style="margin-top:0;margin-bottom:10px">{pill(c['status'])}</p>
  <p style="font-size:16px;color:var(--text)">{e(c['status_summary'])}</p>
  <p class="muted" style="margin-bottom:0;font-size:13.5px">Last checked: <strong>{e(c['last_checked'] or 'not yet')}</strong> &middot; {len(c['sources'])} cited sources ({primaries} primary, {secondaries} secondary) &middot; <a href="../methodology.html">What this status means</a></p>
</div>
{schemes_html}{facts_html}{sources_html}{log_html}

<div class="chain-actions">
  <span class="muted" style="font-size:14px">Embed this status badge or report a newer primary source:</span>
  <div class="btn-row" style="margin-top:0">
    <a class="btn btn-secondary" href="../compare.html?chains={e(cmp_ids)}">Compare {e(c['name'])}</a>
    <a class="btn btn-secondary" href="../developers.html?chain={e(c['id'])}">Embed badge</a>
    <a class="btn btn-secondary" href="{e(cfg['corrections_url'])}">Report a correction</a>
  </div>
</div>

{alerts_widget(cfg, depth=1, context=f"{c['name']} ({c['symbol']}) and top-30 networks")}

<p class="muted" style="font-size:13.5px">This page describes public technical information about {e(c['name'])}'s transaction signatures. It is not a rating of the asset's value, safety, or legitimacy, and not investment advice.</p>

<nav class="pager" aria-label="Adjacent networks">{pager_left}{pager_right}</nav>
</div>"""

    desc = f"{c['name']} ({c['symbol']}) post-quantum signature status: {STATUS_LABELS[c['status']]}. {c['status_summary']}"
    base = cfg.get("site_url", "").rstrip("/")
    json_ld = {
        "@context": "https://schema.org",
        "@type": "TechArticle",
        "headline": f"{c['name']} ({c['symbol']}) Post-Quantum Readiness",
        "description": desc,
        "dateModified": c.get("last_checked") or "",
        "url": f"{base}/chains/{c['id']}.html" if base else "",
    }
    return layout(
        f"Is {c['name']} ({c['symbol']}) Quantum Resistant? Status & Sources | {cfg['site_name']}",
        body, cfg, 1, preview, description=desc, rel_url=f"chains/{c['id']}.html", active_nav="index", json_ld=json_ld
    )


def build_changelog(chains, cfg, preview):
    entries = [(x["date"], c, x["change"]) for c in chains.values() for x in c["changelog"]]
    entries.sort(key=lambda t: (t[0], t[1]["name"]), reverse=True)
    grouped = {}
    for d, c, ch in entries:
        grouped.setdefault(d, []).append((c, ch))

    sections = []
    for d, items in grouped.items():
        lis = "".join(
            f'<li><a href="chains/{e(c["id"])}.html"><strong>{e(c["name"])}</strong></a> '
            f'<span class="muted">({e(c["symbol"])})</span>: {e(ch)}</li>'
            for c, ch in items
        )
        sections.append(f'<div class="card"><h2 style="margin-top:0;font-size:18px">{e(d)} <span class="muted" style="font-weight:500">({len(items)} updates)</span></h2><ul style="margin:0;padding-left:20px">{lis}</ul></div>')

    body = f"""<div class="wrap-narrow">
<h1>Change log</h1>
<p class="lead">Every rating change and editorial update, newest first. Subscribe via <a href="feed.xml">RSS</a> or join our status-change alert list below.</p>
{''.join(sections) or '<p>No changes yet.</p>'}
{alerts_widget(cfg, depth=0, context="Change log updates")}
</div>"""
    return layout(
        f"Change log | {cfg['site_name']}", body, cfg, 0, preview,
        description="Every post-quantum readiness rating change across 30 tracked blockchains, newest first.",
        rel_url="changelog.html", active_nav="changelog"
    )


def build_sample_report(chains, vol, stats, cfg, preview):
    """Generates a free 3-network executive preview of the Pro Report so buyers see the exact quality."""
    sample_ids = ["bitcoin", "qrl", "algorand"]
    ordered = ordered_chains(chains, vol)
    rank_map = {c["id"]: i for i, c in enumerate(ordered, 1)}
    chosen = [chains[cid] for cid in sample_ids if cid in chains]

    cards = []
    for c in chosen:
        schemes = ", ".join(
            f'{s["name"]} ({"Vulnerable" if s["quantum_vulnerable"] else "Post-quantum"})'
            for s in c["signature_schemes"]
        )
        facts = "".join(f"<li>{e(f['text'])}</li>" for f in c["facts"])
        srcs = "".join(
            f'<li>[{i+1}] <a href="{e(s["url"])}" rel="nofollow noopener noreferrer" target="_blank">{e(s["title"])}</a> — {e(s["publisher"])} ({e(s["type"])})</li>'
            for i, s in enumerate(c["sources"])
        )
        cards.append(
            f'<div class="card status-hero {e(c["status"])}">'
            f'<div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px;align-items:center">'
            f'<h3 style="margin:0">{e(c["name"])} ({e(c["symbol"])}) <span class="muted" style="font-weight:500">· Rank #{rank_map.get(c["id"], "-")}</span></h3>'
            f'{pill(c["status"])}</div>'
            f'<p style="margin-top:10px"><strong>Summary:</strong> {e(c["status_summary"])}</p>'
            f'<p><strong>Signature schemes:</strong> {e(schemes)}</p>'
            f'<p style="margin-bottom:6px"><strong>Cited technical facts:</strong></p><ul class="facts">{facts}</ul>'
            f'<p style="margin-bottom:6px"><strong>Sources ({len(c["sources"])}):</strong></p><ul class="sources" style="font-size:13.5px">{srcs}</ul>'
            f'</div>'
        )

    m_price = cfg.get("newsletter_monthly_price", "$5/mo")
    body = f"""<div class="wrap-narrow">
<p><a href="news.html">&larr; Back to News &amp; Reality Checks</a></p>
<div class="eyebrow"><span class="dot"></span>Briefing Excerpt &middot; 3 of {stats['chain_count']} Networks &middot; As of {e(stats['last_updated'])}</div>
<h1>Compiled Briefing Sample Excerpt</h1>
<p class="lead">This excerpt shows 3 of the {stats['chain_count']} network dossiers compiled directly from our primary-source dataset ({stats['source_count']} cited sources across all {stats['chain_count']} networks).</p>

<div class="kpi-grid">
  <div class="kpi"><div class="num">{stats['chain_count']}</div><div class="lbl">Networks tracked</div></div>
  <div class="kpi"><div class="num">{stats['source_count']}</div><div class="lbl">Verified source URLs</div></div>
  <div class="kpi"><div class="num">{stats['primary_source_count']}</div><div class="lbl">Primary docs / BIPs / code</div></div>
  <div class="kpi"><div class="num">Free</div><div class="lbl">Public tracker &amp; JSON</div></div>
</div>

<h2>Sample Network Dossiers (3 of {stats['chain_count']})</h2>
{''.join(cards)}

{feedback_strip(cfg, depth=0)}
</div>"""
    return layout(
        f"Sample Report Preview | {cfg['site_name']}", body, cfg, 0, preview,
        description="Free 3-network sample excerpt of the Quantum Crypto Readiness briefing and dataset.",
        rel_url="sample-report.html", active_nav="news"
    )


def build_news(news_items, chains, cfg, preview):
    cat_labels = {
        "reality_check": "Reality Check",
        "protocol": "Protocol Update",
        "standards": "Standards",
    }
    counts = {k: sum(1 for x in news_items if x.get("category") == k) for k in cat_labels}

    cards = []
    for item in news_items:
        cat = item.get("category", "protocol")
        lbl = cat_labels.get(cat, "Update")
        if item.get("claim"):
            body_block = (
                f'<div class="claim-grid">'
                f'<div class="claim-box"><div class="box-kicker">Social Media Claim</div><div>{e(item["claim"])}</div></div>'
                f'<div class="reality-box"><div class="box-kicker">Primary-Source Reality</div><div>{e(item["reality"])}</div></div>'
                f'</div>'
            )
        else:
            body_block = f'<p style="color:var(--text-2);margin-bottom:12px">{e(item["reality"])}</p>'

        takeaway = f'<div class="news-takeaway"><strong>Bottom line:</strong> {e(item["takeaway"])}</div>' if item.get("takeaway") else ""
        chain_chips = "".join(
            f'<a class="news-chip" href="chains/{e(cid)}.html">{e(chains[cid]["name"])} ({e(chains[cid]["symbol"])})</a>'
            for cid in item.get("chains", []) if cid in chains
        )
        src_links = "".join(
            f'<a href="{e(s["url"])}" rel="nofollow noopener noreferrer" target="_blank">{e(s["publisher"])}: {e(s["title"])} ({e(s["type"])})</a>'
            for s in item.get("sources", [])
        )
        cards.append(
            f'<article class="news-card {e(cat)}" data-cat="{e(cat)}" id="{e(item["id"])}">'
            f'<div class="news-meta"><span class="news-tag {e(cat)}">{e(lbl)}</span><span class="news-date">{e(item["date"])}</span></div>'
            f'<h2>{e(item["title"])}</h2>'
            f'{body_block}{takeaway}'
            f'<div class="news-foot">'
            f'<div class="news-chips">{chain_chips}</div>'
            f'<div class="news-srcs">{src_links}</div>'
            f'</div></article>'
        )

    news_js = """<script>
(function(){
  var btns = Array.prototype.slice.call(document.querySelectorAll('.news-filter'));
  var cards = Array.prototype.slice.call(document.querySelectorAll('.news-card'));
  btns.forEach(function(b){
    b.addEventListener('click', function(){
      var cat = b.getAttribute('data-cat');
      btns.forEach(function(x){
        var act = x === b;
        x.classList.toggle('active', act);
        x.setAttribute('aria-pressed', act ? 'true' : 'false');
      });
      cards.forEach(function(c){
        c.style.display = (cat === 'all' || c.getAttribute('data-cat') === cat) ? '' : 'none';
      });
    });
  });
})();
</script>"""

    body = f"""<div class="wrap-narrow">
<div class="eyebrow"><span class="dot"></span><span class="eyebrow-txt">Primary-Sourced News &amp; Myth Checks &middot; Zero Hype</span></div>
<h1>Quantum Crypto News &amp; Reality Checks</h1>
<p class="lead">Calm, source-cited breakdowns separating viral social-media quantum panic from real cryptographic progress—plus major post-quantum blockchain milestones.</p>

<div class="filter-pills" role="group" aria-label="Filter news by category">
  <button type="button" class="filter-pill news-filter active" data-cat="all" aria-pressed="true">All <span class="cnt">{len(news_items)}</span></button>
  <button type="button" class="filter-pill news-filter" data-cat="reality_check" aria-pressed="false"><span class="swatch" style="background:var(--s-planned)"></span>Reality Checks <span class="cnt">{counts['reality_check']}</span></button>
  <button type="button" class="filter-pill news-filter" data-cat="protocol" aria-pressed="false"><span class="swatch" style="background:var(--s-testing)"></span>Protocol Updates <span class="cnt">{counts['protocol']}</span></button>
  <button type="button" class="filter-pill news-filter" data-cat="standards" aria-pressed="false"><span class="swatch" style="background:var(--s-live_default)"></span>Standards <span class="cnt">{counts['standards']}</span></button>
</div>

{top_request_bar(cfg)}

<div class="news-list">{''.join(cards)}</div>

<p class="muted" style="margin-top:20px;font-size:13.5px">Seen a viral quantum claim or a new official protocol milestone we should check? <a href="{e(cfg['corrections_url'])}">Submit a source</a>. Educational technical information only—not financial, investment, legal, or security advice.</p>
</div>{news_js}"""

    return layout(
        f"Quantum Crypto News & Reality Checks | {cfg['site_name']}", body, cfg, 0, preview,
        description="Primary-sourced post-quantum crypto news and calm reality checks addressing viral social-media fears about quantum computers breaking Bitcoin and blockchains.",
        rel_url="news.html", active_nav="news"
    )


def build_compare(chains, vol, stats, cfg, preview):
    ordered = ordered_chains(chains, vol)
    step_map = {"none": 1, "unverified": 1, "planned": 2, "testing": 3, "live_optin": 4, "live_default": 5}
    data = {}
    options = []
    for idx, c in enumerate(ordered, 1):
        prim = sum(1 for s in c["sources"] if s["type"] == "primary")
        sec = len(c["sources"]) - prim
        data[c["id"]] = {
            "id": c["id"],
            "rank": idx,
            "name": c["name"],
            "symbol": c["symbol"],
            "status": c["status"],
            "status_label": STATUS_LABELS[c["status"]],
            "stage": step_map.get(c["status"], 1),
            "summary": c["status_summary"],
            "has_pq": any(not s["quantum_vulnerable"] for s in c["signature_schemes"]),
            "schemes": [
                {"short": short_scheme_label(s["name"]), "full": s["name"], "vuln": s["quantum_vulnerable"]}
                for s in c["signature_schemes"]
            ],
            "sources_total": len(c["sources"]),
            "sources_primary": prim,
            "sources_secondary": sec,
            "facts_count": len(c["facts"]),
            "last_checked": c["last_checked"] or "-",
        }
        options.append(f'<option value="{e(c["id"])}">#{idx} {e(c["name"])} ({e(c["symbol"])})</option>')

    opts_html = "".join(options)
    data_json = json.dumps(data).replace("</", "<\\/")

    compare_js = f"""<script>
(function(){{
  var DATA = {data_json};
  var selA = document.getElementById('cmp-sel-0');
  var selB = document.getElementById('cmp-sel-1');
  var swapBtn = document.getElementById('cmp-swap');
  var out = document.getElementById('cmp-output');
  var shareBtn = document.getElementById('cmp-copy-url');
  var presetBtns = Array.prototype.slice.call(document.querySelectorAll('[data-preset]'));

  function esc(s){{
    return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
  }}

  function setPair(a, b){{
    if(DATA[a]) selA.value = a;
    if(DATA[b]) selB.value = b;
  }}

  function syncPresets(a, b){{
    var key = a + ',' + b;
    presetBtns.forEach(function(btn){{
      btn.classList.toggle('active', btn.getAttribute('data-preset') === key);
    }});
  }}

  function headCell(c){{
    var steps = [1,2,3,4,5].map(function(n){{
      return '<div class="vs-step' + (n <= c.stage ? ' on ' + esc(c.status) : '') + '"></div>';
    }}).join('');
    return '<div class="vs-cell ' + esc(c.status) + '">' +
      '<h2 class="vs-name"><a href="chains/' + esc(c.id) + '.html">' + esc(c.name) + '</a></h2>' +
      '<div class="vs-sub">' + esc(c.symbol) + ' &middot; #' + c.rank + ' by 30d volume</div>' +
      '<span class="pill ' + esc(c.status) + '">' + esc(c.status_label) + '</span>' +
      '<div class="vs-meter">' +
        '<div class="vs-meter-lbl"><span>Migration stage</span><span>' + c.stage + ' / 5</span></div>' +
        '<div class="vs-steps" aria-hidden="true">' + steps + '</div>' +
      '</div>' +
    '</div>';
  }}

  function row(label, fnA, fnB){{
    return '<div class="vs-row"><div class="vs-label">' + label + '</div>' +
      '<div class="vs-cell">' + fnA + '</div>' +
      '<div class="vs-cell">' + fnB + '</div></div>';
  }}

  function schemeHtml(c){{
    return '<div class="scheme-list">' + c.schemes.map(function(s){{
      var cls = s.vuln ? 'scheme-tag' : 'scheme-tag pq';
      var pre = s.vuln ? '' : 'PQ · ';
      return '<span class="' + cls + '" title="' + esc(s.full) + '">' + pre + esc(s.short) + '</span>';
    }}).join('') + '</div>';
  }}

  function pqHtml(c){{
    return c.has_pq
      ? '<span class="vuln-no">Yes — Post-quantum active or testing</span>'
      : '<span class="vuln-yes">No — Classical elliptic-curve only</span>';
  }}

  function srcHtml(c){{
    return '<strong>' + c.sources_total + ' cited sources</strong> <span class="muted">(' + c.sources_primary + ' primary, ' + c.sources_secondary + ' secondary)</span>';
  }}

  function render(pushUrl){{
    var a = DATA[selA.value] || DATA['bitcoin'];
    var b = DATA[selB.value] || DATA['qrl'];
    syncPresets(a.id, b.id);
    if(pushUrl && window.history && window.history.replaceState){{
      var u = new URL(window.location.href);
      u.searchParams.set('chains', a.id + ',' + b.id);
      window.history.replaceState(null, '', u.toString());
    }}
    out.innerHTML = '<div class="vs-sheet">' +
      '<div class="vs-row vs-head"><div class="vs-label">Network</div>' + headCell(a) + headCell(b) + '</div>' +
      row('Post-quantum scheme', pqHtml(a), pqHtml(b)) +
      row('Signature schemes', schemeHtml(a), schemeHtml(b)) +
      row('Current status', esc(a.summary), esc(b.summary)) +
      row('Verification', srcHtml(a), srcHtml(b)) +
      row('Cited facts', a.facts_count + ' sourced facts', b.facts_count + ' sourced facts') +
      row('Last checked', '<span style="font-family:var(--mono)">' + esc(a.last_checked) + '</span>', '<span style="font-family:var(--mono)">' + esc(b.last_checked) + '</span>') +
      row('Full dossier', '<a class="vs-dossier" href="chains/' + esc(a.id) + '.html">Read ' + esc(a.name) + ' &rarr;</a>', '<a class="vs-dossier" href="chains/' + esc(b.id) + '.html">Read ' + esc(b.name) + ' &rarr;</a>') +
    '</div>';
  }}

  var params = new URLSearchParams(window.location.search);
  var raw = (params.get('chains') || '').split(',').map(function(x){{ return x.trim().toLowerCase(); }}).filter(function(x){{ return !!DATA[x]; }});
  var uniq = [];
  raw.forEach(function(x){{ if(uniq.indexOf(x) === -1) uniq.push(x); }});
  if(uniq.length >= 2) setPair(uniq[0], uniq[1]);
  else if(uniq.length === 1) setPair(uniq[0], uniq[0] === 'qrl' ? 'bitcoin' : 'qrl');
  else setPair('bitcoin', 'qrl');
  render(false);

  selA.addEventListener('change', function(){{ render(true); }});
  selB.addEventListener('change', function(){{ render(true); }});
  if(swapBtn){{
    swapBtn.addEventListener('click', function(){{
      var tmp = selA.value;
      selA.value = selB.value;
      selB.value = tmp;
      render(true);
    }});
  }}
  presetBtns.forEach(function(btn){{
    btn.addEventListener('click', function(){{
      var pair = btn.getAttribute('data-preset').split(',');
      setPair(pair[0], pair[1]);
      render(true);
    }});
  }});
  if(shareBtn){{
    shareBtn.addEventListener('click', function(){{
      if(navigator.clipboard){{
        navigator.clipboard.writeText(window.location.href).then(function(){{
          var old = shareBtn.textContent;
          shareBtn.textContent = 'Copied link';
          setTimeout(function(){{ shareBtn.textContent = old; }}, 1800);
        }});
      }}
    }});
  }}
}})();
</script>"""

    body = f"""<div class="eyebrow"><span class="dot"></span><span class="eyebrow-txt">Head-to-Head Technical Comparison</span></div>
<h1>Compare Two Blockchains</h1>
<p class="lead">Put any two tracked networks side by side to compare signature schemes, migration stage, and primary-source verification.</p>

<section class="cmp-bar" aria-label="Comparison controls">
  <div class="snapshot-head">
    <div class="filter-pills">
      <button type="button" class="filter-pill" data-preset="bitcoin,qrl">BTC vs QRL</button>
      <button type="button" class="filter-pill" data-preset="bitcoin,ethereum">BTC vs ETH</button>
      <button type="button" class="filter-pill" data-preset="ethereum,solana">ETH vs SOL</button>
      <button type="button" class="filter-pill" data-preset="near,algorand">NEAR vs Algorand</button>
      <button type="button" class="filter-pill" data-preset="bitcoin,monero">BTC vs Monero</button>
    </div>
    <button id="cmp-copy-url" class="copy-btn" type="button">Copy link</button>
  </div>
  <div class="cmp-pickers">
    <div class="cmp-slot"><label for="cmp-sel-0">Network A</label><select id="cmp-sel-0" class="select-input">{opts_html}</select></div>
    <button id="cmp-swap" class="swap-btn" type="button" title="Swap networks" aria-label="Swap networks">&#8644;</button>
    <div class="cmp-slot"><label for="cmp-sel-1">Network B</label><select id="cmp-sel-1" class="select-input">{opts_html}</select></div>
  </div>
</section>

<div id="cmp-output"></div>

<p class="muted" style="margin-top:16px;font-size:13.5px">Technical comparison of public transaction signature data only. Not financial, investment, legal, or security advice. See our <a href="disclaimer.html">Disclaimer</a>.</p>
{compare_js}"""

    return layout(
        f"Compare Networks | {cfg['site_name']}", body, cfg, 0, preview,
        description="Compare post-quantum signature readiness, cryptographic schemes, and primary sources between any two blockchains side by side.",
        rel_url="compare.html", active_nav="compare"
    )


def build_badge_svg(c):
    colors = {
        "live_default": "#059669",
        "live_optin": "#0d9488",
        "testing": "#2563eb",
        "planned": "#b45309",
        "none": "#dc2626",
        "unverified": "#475569",
    }
    left_txt = f"Quantum Readiness · {c['symbol']}"
    right_txt = STATUS_LABELS[c["status"]]
    left_w = max(124, int(len(left_txt) * 6.5) + 18)
    right_w = max(72, int(len(right_txt) * 6.6) + 18)
    total_w = left_w + right_w
    col = colors.get(c["status"], "#475569")
    lx = left_w / 2
    rx = left_w + right_w / 2
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{total_w}" height="24" role="img" aria-label="{e(left_txt)}: {e(right_txt)}">'
        f'<title>{e(left_txt)}: {e(right_txt)}</title>'
        f'<clipPath id="r"><rect width="{total_w}" height="24" rx="5" fill="#fff"/></clipPath>'
        f'<g clip-path="url(#r)">'
        f'<rect width="{left_w}" height="24" fill="#121824"/>'
        f'<rect x="{left_w}" width="{right_w}" height="24" fill="{col}"/>'
        f'</g>'
        f'<g fill="#fff" text-anchor="middle" font-family="Verdana,Geneva,DejaVu Sans,sans-serif" font-size="11">'
        f'<text x="{lx:.1f}" y="16" fill="#e2e8f0">{e(left_txt)}</text>'
        f'<text x="{rx:.1f}" y="16" font-weight="700">{e(right_txt)}</text>'
        f'</g></svg>\n'
    )


def build_developers(chains, vol, stats, cfg, preview):
    base = cfg.get("site_url", "").rstrip("/")
    ordered = ordered_chains(chains, vol)
    options = "".join(
        f'<option value="{e(c["id"])}">#{idx} {e(c["name"])} ({e(c["symbol"])}) — {e(STATUS_LABELS[c["status"]])}</option>'
        for idx, c in enumerate(ordered, 1)
    )
    meta = {
        c["id"]: {"name": c["name"], "symbol": c["symbol"], "status_label": STATUS_LABELS[c["status"]]}
        for c in ordered
    }
    meta_json = json.dumps(meta).replace("</", "<\\/")
    mcp_url = (cfg.get("mcp_url") or "").strip()
    mcp_display = mcp_url if mcp_url.startswith("https://") else "https://quantum-readiness-mcp.<your-subdomain>.workers.dev/mcp"
    mcp_note = (
        f'<p class="muted" style="font-size:13.5px">Live Streamable HTTP endpoint: <code>{e(mcp_url)}</code> — zero API key, 100% read-only.</p>'
        if mcp_url.startswith("https://")
        else '<p class="muted" style="font-size:13.5px">Source code is included in <code>mcp-server/</code> in our <a href="https://github.com/QuantumCryptoReady/quantum-crypto-readiness">public GitHub repo</a> (single-file Cloudflare Worker, zero dependencies, 5 read-only MCP tools).</p>'
    )

    dev_js = f"""<script>
(function(){{
  var BASE = {json.dumps(base)};
  var META = {meta_json};
  var sel = document.getElementById('badge-chain-sel');
  var img = document.getElementById('badge-preview-img');
  var link = document.getElementById('badge-preview-link');
  var mdEl = document.getElementById('badge-md');
  var htmlEl = document.getElementById('badge-html');

  function update(){{
    var id = sel.value || 'bitcoin';
    var m = META[id] || META['bitcoin'];
    var badgeRel = 'badges/' + id + '.svg';
    var badgeAbs = BASE + '/badges/' + id + '.svg';
    var pageAbs = BASE + '/chains/' + id + '.html';
    img.src = badgeRel;
    img.alt = m.name + ' quantum readiness: ' + m.status_label;
    link.href = 'chains/' + id + '.html';
    mdEl.textContent = '[![Quantum Readiness: ' + m.name + '](' + badgeAbs + ')](' + pageAbs + ')';
    htmlEl.textContent = '<a href="' + pageAbs + '" target="_blank" rel="noopener"><img src="' + badgeAbs + '" alt="Quantum Readiness: ' + m.name + '"></a>';
  }}

  var p = new URLSearchParams(window.location.search).get('chain');
  if(p && META[p.toLowerCase()]) sel.value = p.toLowerCase();
  update();
  sel.addEventListener('change', update);

  document.querySelectorAll('[data-copy-target]').forEach(function(btn){{
    btn.addEventListener('click', function(){{
      var target = document.getElementById(btn.getAttribute('data-copy-target'));
      if(target && navigator.clipboard){{
        navigator.clipboard.writeText(target.textContent).then(function(){{
          var old = btn.textContent;
          btn.textContent = 'Copied';
          setTimeout(function(){{ btn.textContent = old; }}, 1600);
        }});
      }}
    }});
  }});
}})();
</script>"""

    claude_cmd = f"claude mcp add --transport http quantum-readiness {mcp_display}"
    body = f"""<div class="wrap-narrow">
<div class="eyebrow"><span class="dot"></span><span class="eyebrow-txt">Free Open Data &middot; Live SVG Badges &middot; Read-Only MCP</span></div>
<h1>API, Live Badges &amp; AI Agents</h1>
<p class="lead">Everything on {e(cfg['site_name'])} is structured, primary-sourced, and free to integrate into websites, GitHub READMEs, research notebooks, and AI agents.</p>

<h2>1. Embed a live Quantum Readiness badge</h2>
<p class="muted">Drop a live SVG badge into any GitHub README, blog post, or documentation page. Badges update automatically whenever our weekly primary-source review updates a network's rating.</p>
<div class="embed-box">
  <label for="badge-chain-sel" style="display:block;font:600 11px/1.2 var(--mono);text-transform:uppercase;letter-spacing:.06em;color:var(--muted);margin-bottom:6px">Choose a network ({stats['chain_count']} available)</label>
  <select id="badge-chain-sel" class="select-input">{options}</select>
  <div class="embed-preview">
    <a id="badge-preview-link" href="chains/bitcoin.html"><img id="badge-preview-img" src="badges/bitcoin.svg" alt="Quantum Readiness badge" height="24"></a>
    <span class="muted" style="font-size:12.5px">Auto-updates on every rating change</span>
  </div>
  <div style="font:600 11px/1.2 var(--mono);text-transform:uppercase;letter-spacing:.06em;color:var(--muted);margin-top:12px">Markdown (GitHub README / Docs)</div>
  <div class="code-block-wrap"><pre><code id="badge-md"></code></pre><button type="button" class="copy-code-btn" data-copy-target="badge-md">Copy</button></div>
  <div style="font:600 11px/1.2 var(--mono);text-transform:uppercase;letter-spacing:.06em;color:var(--muted);margin-top:12px">HTML (Websites / Blogs)</div>
  <div class="code-block-wrap"><pre><code id="badge-html"></code></pre><button type="button" class="copy-code-btn" data-copy-target="badge-html">Copy</button></div>
</div>

<h2>2. Static JSON, RSS &amp; AI-Agent endpoints</h2>
<p class="muted">Zero authentication, zero rate limits, served globally over HTTPS and updated automatically on every build:</p>
<div class="table-scroll">
  <table>
    <thead><tr><th>Endpoint</th><th>Format</th><th>Contents</th></tr></thead>
    <tbody>
      <tr><td><a href="api/v1/summary.json"><code>/api/v1/summary.json</code></a></td><td>JSON</td><td>All {stats['chain_count']} networks: status, volume rank, signature schemes, and source counts</td></tr>
      <tr><td><a href="api/v1/chains.json"><code>/api/v1/chains.json</code></a></td><td>JSON</td><td>Complete records with every cited fact, primary/secondary source URL, and changelog</td></tr>
      <tr><td><a href="api/v1/news.json"><code>/api/v1/news.json</code></a></td><td>JSON</td><td>Latest crypto quantum news and social-media reality checks with sources</td></tr>
      <tr><td><a href="llms.txt"><code>/llms.txt</code></a></td><td>Markdown</td><td>Compact directory optimized for AI assistants and search agents</td></tr>
      <tr><td><a href="feed.xml"><code>/feed.xml</code></a></td><td>RSS 2.0</td><td>Live feed of news reality checks and network rating changes</td></tr>
    </tbody>
  </table>
</div>

<h2>3. Read-Only MCP Server (for Claude, Cursor &amp; AI Agents)</h2>
<p class="muted">Give any MCP-compatible AI assistant live, primary-sourced tools—<code>get_chain_readiness</code>, <code>compare_chains</code>, <code>list_chains</code>, <code>get_quantum_news</code>, and <code>explain_address_format</code>—100% read-only with no wallets, no transactions, and no API key.</p>
{mcp_note}
<div class="code-block-wrap"><pre><code id="mcp-cmd">{e(claude_cmd)}</code></pre><button type="button" class="copy-code-btn" data-copy-target="mcp-cmd">Copy</button></div>

{feedback_strip(cfg, depth=0)}
</div>{dev_js}"""

    return layout(
        f"API, Live Badges & MCP | {cfg['site_name']}", body, cfg, 0, preview,
        description="Embed live post-quantum readiness SVG badges, fetch free public JSON endpoints, or connect our read-only MCP server to AI agents.",
        rel_url="developers.html", active_nav="developers"
    )


def build_full_chains_json(chains, vol, stats, cfg):
    base = cfg.get("site_url", "").rstrip("/")
    ordered = ordered_chains(chains, vol)
    return {
        "schema_version": "1.0-full",
        "site_name": cfg["site_name"],
        "generated_at": stats["last_updated"],
        "disclaimer": "Educational technical information about transaction signatures only. Not financial, investment, legal, or security advice.",
        "networks": [
            {
                "volume_rank": idx,
                "status_label": STATUS_LABELS[c["status"]],
                "has_post_quantum_scheme": any(not s["quantum_vulnerable"] for s in c["signature_schemes"]),
                "url": f"{base}/chains/{c['id']}.html" if base else f"chains/{c['id']}.html",
                "badge_url": f"{base}/badges/{c['id']}.svg" if base else f"badges/{c['id']}.svg",
                **c,
            }
            for idx, c in enumerate(ordered, 1)
        ],
    }


def build_news_json(news_items, stats, cfg):
    base = cfg.get("site_url", "").rstrip("/")
    return {
        "schema_version": "1.0",
        "site_name": cfg["site_name"],
        "generated_at": stats["last_updated"],
        "url": f"{base}/news.html" if base else "news.html",
        "items": news_items,
    }


def build_rss(chains, news_items, cfg):
    base = cfg.get("site_url", "").rstrip("/")
    entries = []
    for n in news_items:
        entries.append((
            n["date"],
            n["title"],
            f"{base}/news.html#{n['id']}" if base else f"news.html#{n['id']}",
            f"news-{n['id']}",
            n.get("takeaway") or n.get("reality", ""),
        ))
    for c in chains.values():
        for x in c["changelog"]:
            entries.append((
                x["date"],
                f"{c['name']} ({c['symbol']}): {STATUS_LABELS[c['status']]}",
                f"{base}/chains/{c['id']}.html" if base else f"chains/{c['id']}.html",
                f"{c['id']}-{x['date']}-{abs(hash(x['change'])) % 100000}",
                f"{x['change']} — {c['status_summary']}",
            ))
    entries.sort(key=lambda t: (t[0], t[1]), reverse=True)
    items = []
    for d, title, link, guid, desc in entries[:50]:
        dt_obj = dt.datetime.fromisoformat(d).replace(tzinfo=dt.timezone.utc)
        pub = email.utils.format_datetime(dt_obj)
        items.append(
            f"<item><title>{e(title)}</title>"
            f"<link>{e(link)}</link><guid isPermaLink=\"false\">{e(guid)}</guid>"
            f"<pubDate>{pub}</pubDate><description>{e(desc)}</description></item>"
        )
    now_rfc = email.utils.format_datetime(dt.datetime.now(dt.timezone.utc))
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>\n'
        f'<title>{e(cfg["site_name"])} — News &amp; Change Log</title>\n'
        f'<link>{e(base)}/index.html</link>\n'
        f'<atom:link href="{e(base)}/feed.xml" rel="self" type="application/rss+xml"/>\n'
        f'<description>{e(cfg["tagline"])}</description>\n'
        f'<language>en-us</language><lastBuildDate>{now_rfc}</lastBuildDate>\n'
        + "\n".join(items)
        + "\n</channel></rss>\n"
    )


def build_public_json(chains, vol, stats, cfg):
    base = cfg.get("site_url", "").rstrip("/")
    ordered = ordered_chains(chains, vol)
    networks = []
    for idx, c in enumerate(ordered, 1):
        primaries = sum(1 for s in c["sources"] if s["type"] == "primary")
        networks.append({
            "volume_rank": idx,
            "id": c["id"],
            "name": c["name"],
            "symbol": c["symbol"],
            "status": c["status"],
            "status_label": STATUS_LABELS[c["status"]],
            "status_summary": c["status_summary"],
            "has_post_quantum_scheme": any(not s["quantum_vulnerable"] for s in c["signature_schemes"]),
            "signature_schemes": [
                {"name": s["name"], "quantum_vulnerable": s["quantum_vulnerable"]}
                for s in c["signature_schemes"]
            ],
            "source_count": len(c["sources"]),
            "primary_source_count": primaries,
            "last_checked": c["last_checked"],
            "url": f"{base}/chains/{c['id']}.html" if base else f"chains/{c['id']}.html",
        })
    return {
        "schema_version": "1.0",
        "site_name": cfg["site_name"],
        "generated_at": stats["last_updated"],
        "methodology_url": f"{base}/methodology.html" if base else "methodology.html",
        "disclaimer": "Educational technical information about transaction signatures only. Not financial, investment, legal, or security advice.",
        "news_url": f"{base}/news.html" if base else "news.html",
        "summary": {
            "total_networks": stats["chain_count"],
            "total_sources": stats["source_count"],
            "primary_sources": stats["primary_source_count"],
            "counts_by_status": stats["counts"],
        },
        "networks": networks,
    }


def build_llms_txt(chains, vol, stats, cfg):
    base = cfg.get("site_url", "").rstrip("/")
    ordered = ordered_chains(chains, vol)
    lines = [
        f"# {cfg['site_name']}",
        "",
        f"> {cfg['tagline']}",
        "",
        f"Last updated: {stats['last_updated']} | Networks tracked: {stats['chain_count']} | Cited sources: {stats['source_count']} ({stats['primary_source_count']} primary)",
        "Scope: Transaction signature quantum resistance only. Educational technical information, not financial or investment advice.",
        "",
        "## Core Pages",
        f"- [Tracker]({base}/index.html): Interactive table of all {stats['chain_count']} networks ordered by 30-day trading volume.",
        f"- [Compare Networks]({base}/compare.html): Head-to-head side-by-side comparison of any two blockchains.",
        f"- [News & Reality Checks]({base}/news.html): Primary-sourced crypto quantum news and myth checks addressing social-media fears.",
        f"- [API, Live Badges & MCP]({base}/developers.html): Embeddable SVG badges, public JSON endpoints, and read-only MCP server docs.",
        f"- [Quantum Exposure Guide]({base}/guide.html): Plain-English explanation of Shor vs. Grover, exposed public keys, and NIST PQC schemes.",
        f"- [How We Rate]({base}/methodology.html): Evidence rules, status definitions, and independence policy.",
        f"- [Change Log]({base}/changelog.html): Chronological log of rating updates.",
        f"- [Public JSON Summary]({base}/api/v1/summary.json): Machine-readable summary of all {stats['chain_count']} networks.",
        f"- [Full Chains JSON]({base}/api/v1/chains.json): Complete dataset with cited facts and primary source URLs.",
        f"- [News & Reality Checks JSON]({base}/api/v1/news.json): Structured news and myth-check feed.",
        f"- [RSS Feed]({base}/feed.xml): RSS 2.0 feed of rating changes.",
        "",
        "## Tracked Networks",
    ]
    for idx, c in enumerate(ordered, 1):
        schemes = ", ".join(short_scheme_label(s["name"]) for s in c["signature_schemes"])
        lines.append(
            f"- [#{idx} {c['name']} ({c['symbol']})]({base}/chains/{c['id']}.html): "
            f"{STATUS_LABELS[c['status']]} | Schemes: {schemes} | {c['status_summary']}"
        )
    return "\n".join(lines) + "\n"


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
    news_items = load_news()
    vol = load_volume_order()
    stats = compute_stats(chains)
    ordered = ordered_chains(chains, vol)

    if DIST.exists():
        shutil.rmtree(DIST)
    (DIST / "chains").mkdir(parents=True)
    (DIST / "badges").mkdir(parents=True)
    (DIST / "api" / "v1").mkdir(parents=True)

    (DIST / "styles.css").write_text(CSS.strip() + "\n", encoding="utf-8")
    (DIST / "index.html").write_text(build_index(chains, vol, stats, cfg, preview), encoding="utf-8")
    (DIST / "compare.html").write_text(build_compare(chains, vol, stats, cfg, preview), encoding="utf-8")
    (DIST / "news.html").write_text(build_news(news_items, chains, cfg, preview), encoding="utf-8")
    (DIST / "developers.html").write_text(build_developers(chains, vol, stats, cfg, preview), encoding="utf-8")
    (DIST / "changelog.html").write_text(build_changelog(chains, cfg, preview), encoding="utf-8")
    (DIST / "sample-report.html").write_text(build_sample_report(chains, vol, stats, cfg, preview), encoding="utf-8")

    for idx, c in enumerate(ordered):
        prev_c = ordered[idx - 1] if idx > 0 else None
        next_c = ordered[idx + 1] if idx + 1 < len(ordered) else None
        (DIST / "chains" / f"{c['id']}.html").write_text(
            build_chain(c, idx + 1, prev_c, next_c, cfg, preview), encoding="utf-8"
        )
        (DIST / "badges" / f"{c['id']}.svg").write_text(build_badge_svg(c), encoding="utf-8")

    for slug, label, desc in PAGES:
        raw = (ROOT / "content" / f"{slug}.html").read_text(encoding="utf-8")
        content = f'<div class="wrap-narrow">{fill(raw, cfg, stats)}</div>'
        (DIST / f"{slug}.html").write_text(
            layout(f"{label} | {cfg['site_name']}", content, cfg, 0, preview,
                   description=desc, rel_url=f"{slug}.html", active_nav=slug),
            encoding="utf-8",
        )

    (DIST / "feed.xml").write_text(build_rss(chains, news_items, cfg), encoding="utf-8")
    (DIST / "llms.txt").write_text(build_llms_txt(chains, vol, stats, cfg), encoding="utf-8")
    (DIST / "api" / "v1" / "summary.json").write_text(
        json.dumps(build_public_json(chains, vol, stats, cfg), indent=2) + "\n", encoding="utf-8"
    )
    (DIST / "api" / "v1" / "chains.json").write_text(
        json.dumps(build_full_chains_json(chains, vol, stats, cfg), indent=2) + "\n", encoding="utf-8"
    )
    (DIST / "api" / "v1" / "news.json").write_text(
        json.dumps(build_news_json(news_items, stats, cfg), indent=2) + "\n", encoding="utf-8"
    )

    static = ROOT / "static"
    if static.is_dir():
        for f in static.iterdir():
            if f.is_file():
                shutil.copy(f, DIST / f.name)

    base = cfg.get("site_url", "").rstrip("/")
    robots = "User-agent: *\nAllow: /\n"
    if not preview and base.startswith("https://"):
        robots += f"Sitemap: {base}/sitemap.xml\n"
        urls = (
            ["index.html", "compare.html", "news.html", "developers.html", "changelog.html", "sample-report.html"]
            + [f"{s}.html" for s, _, _ in PAGES]
            + [f"chains/{c['id']}.html" for c in ordered]
        )
        today = dt.date.today().isoformat()
        sm = "".join(f"<url><loc>{e(base)}/{u}</loc><lastmod>{today}</lastmod></url>" for u in urls)
        (DIST / "sitemap.xml").write_text(
            f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{sm}</urlset>',
            encoding="utf-8",
        )
    (DIST / "robots.txt").write_text(robots, encoding="utf-8")

    print(
        f"Built {len(chains)} chain pages, {len(PAGES)} content pages, RSS feed, and public JSON into {DIST}"
        + (" (PREVIEW: placeholders unfilled: " + ", ".join(unfilled) + ")" if preview else "")
    )


if __name__ == "__main__":
    main()
