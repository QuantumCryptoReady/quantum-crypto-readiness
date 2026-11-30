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
    ("newsletter", "Newsletter", "Free monthly quantum-crypto technical briefing covering post-quantum signature proposals, testnets, and primary-source updates across 30 blockchains."),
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
  --bg:#090c12;--bg-subtle:#0e131d;--surface:#121824;--surface-2:#182030;--surface-hover:#1e283b;
  --text:#f8fafc;--text-2:#d5dfec;--muted:#9eb0c8;--line:#222c3e;--line-strong:#34435c;
  --accent:#818cf8;--accent-solid:#6366f1;--accent-hover:#4f46e5;--accent-soft:rgba(99,102,241,.15);
  --warn-bg:#332609;--warn-text:#fde68a;--warn-border:#6b4f12;
  --s-live_default:#34d399;--s-live_default-bg:rgba(52,211,153,.12);
  --s-live_optin:#2dd4bf;--s-live_optin-bg:rgba(45,212,191,.12);
  --s-testing:#60a5fa;--s-testing-bg:rgba(96,165,250,.12);
  --s-planned:#fbbf24;--s-planned-bg:rgba(251,191,36,.12);
  --s-none:#f87171;--s-none-bg:rgba(248,113,113,.12);
  --s-unverified:#94a3b8;--s-unverified-bg:rgba(148,163,184,.12);
  --mono:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;
  --shadow:0 14px 36px rgba(0,0,0,.35);
  --grid-dot:rgba(148,163,184,.11);
}
:root[data-theme="light"]{
  --bg:#f8fafc;--bg-subtle:#f1f5f9;--surface:#ffffff;--surface-2:#f1f5f9;--surface-hover:#eef2f7;
  --text:#0f172a;--text-2:#334155;--muted:#526177;--line:#e2e8f0;--line-strong:#cbd5e1;
  --accent:#4f46e5;--accent-solid:#4f46e5;--accent-hover:#4338ca;--accent-soft:rgba(79,70,229,.09);
  --warn-bg:#fef3c7;--warn-text:#78350f;--warn-border:#f59e0b;
  --s-live_default:#059669;--s-live_default-bg:rgba(5,150,105,.1);
  --s-live_optin:#0d9488;--s-live_optin-bg:rgba(13,148,136,.1);
  --s-testing:#2563eb;--s-testing-bg:rgba(37,99,235,.09);
  --s-planned:#b45309;--s-planned-bg:rgba(180,83,9,.1);
  --s-none:#dc2626;--s-none-bg:rgba(220,38,38,.09);
  --s-unverified:#64748b;--s-unverified-bg:rgba(100,116,139,.1);
  --shadow:0 10px 26px rgba(15,23,42,.06);
  --grid-dot:rgba(15,23,42,.07);
}
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{
  margin:0;color:var(--text);
  background-color:var(--bg);
  background-image:
    radial-gradient(ellipse 80% 420px at 50% -110px,rgba(99,102,241,.16),transparent 70%),
    radial-gradient(ellipse 45% 280px at 85% 0,rgba(52,211,153,.09),transparent 65%),
    radial-gradient(var(--grid-dot) 1px,transparent 1px);
  background-size:100% 100%,100% 100%,24px 24px;
  background-repeat:no-repeat,no-repeat,repeat;
  font:15.5px/1.6 system-ui,-apple-system,"Segoe UI",Roboto,Inter,sans-serif;
  -webkit-font-smoothing:antialiased;
}
a{color:var(--accent);text-decoration-thickness:1px;text-underline-offset:3px}
a:hover{color:var(--text)}
.wrap{max-width:1160px;margin:0 auto;padding:0 20px}
.wrap-narrow{max-width:860px}
header.site{
  position:sticky;top:0;z-index:40;
  border-bottom:1px solid var(--line);
  background:color-mix(in srgb,var(--surface) 88%,transparent);
  backdrop-filter:blur(12px);
}
header.site .wrap{
  display:flex;flex-wrap:wrap;gap:10px 16px;align-items:center;justify-content:space-between;
  padding-top:11px;padding-bottom:11px;
}
.brand{
  display:inline-flex;align-items:center;gap:10px;
  font-weight:700;font-size:15.5px;letter-spacing:-.015em;text-decoration:none;color:var(--text);
}
.brand:hover{color:var(--text)}
.brand-mark{flex-shrink:0}
nav.main-nav{display:flex;flex-wrap:wrap;align-items:center;gap:4px 6px}
nav.main-nav a{
  font-size:14px;font-weight:500;color:var(--muted);text-decoration:none;
  padding:5px 9px;border-radius:8px;transition:color .15s,background .15s;white-space:nowrap;
}
nav.main-nav a:hover,nav.main-nav a[aria-current="page"]{color:var(--text);background:var(--surface-2)}
nav.main-nav a.nav-pro{
  color:var(--accent);background:var(--accent-soft);border:1px solid color-mix(in srgb,var(--accent) 32%,transparent);
  font-weight:600;padding:5px 11px;
}
nav.main-nav a.nav-pro:hover{background:var(--accent-solid);color:#fff;border-color:var(--accent-solid)}
.theme-btn{
  background:var(--surface-2);color:var(--text-2);border:1px solid var(--line);
  border-radius:8px;padding:5px 10px;font-size:13px;font-weight:500;cursor:pointer;line-height:1.2;
  transition:border-color .15s,color .15s;
}
.theme-btn:hover{border-color:var(--line-strong);color:var(--text)}

main{padding:24px 0 56px}
h1{font-size:clamp(24px,3.4vw,36px);line-height:1.15;letter-spacing:-.025em;margin:0 0 10px}
h2{font-size:clamp(20px,2.4vw,24px);letter-spacing:-.015em;margin:32px 0 12px;line-height:1.25}
h3{font-size:17px;margin:20px 0 8px;line-height:1.35}
p{margin:0 0 14px}
.lead{color:var(--muted);font-size:16.5px;line-height:1.55;margin:0 0 16px;max-width:56em}
.eyebrow{
  display:inline-flex;align-items:center;gap:8px;
  font-size:12px;font-weight:600;letter-spacing:.02em;color:var(--text-2);
  background:var(--surface);border:1px solid var(--line);border-radius:99px;
  padding:4px 12px;margin-bottom:12px;max-width:100%;
}
.eyebrow .dot{width:7px;height:7px;border-radius:99px;background:var(--s-live_default);flex-shrink:0}
.eyebrow .eyebrow-txt{line-height:1.35}

.hero-grid{
  display:grid;grid-template-columns:minmax(0,1.45fr) minmax(280px,.85fr);gap:16px 26px;
  align-items:center;margin-bottom:18px;
}
.hero-grid h1{font-size:clamp(24px,3vw,33px);margin-bottom:8px}
.hero-grid .lead{font-size:15.5px;margin-bottom:0}
.hero-stats{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.hstat{
  background:color-mix(in srgb,var(--surface) 92%,transparent);border:1px solid var(--line);
  border-radius:11px;padding:10px 13px;
}
.hstat .num{
  font:800 22px/1.1 var(--mono);letter-spacing:-.02em;color:var(--text);
}
.hstat .num.em{color:var(--s-live_default)}
.hstat .lbl{font-size:12px;color:var(--muted);margin-top:3px;font-weight:500}

.notice{
  background:var(--warn-bg);color:var(--warn-text);border:1px solid var(--warn-border);
  border-radius:12px;padding:12px 16px;font-size:14.5px;margin:0 0 18px;
}

.deck,.snapshot{
  background:var(--surface);border:1px solid var(--line);border-radius:14px;
  padding:15px 17px;margin:0 0 14px;box-shadow:var(--shadow);
}
.snapshot-head{
  display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:6px 12px;
  margin-bottom:10px;font-size:13px;color:var(--muted);
}
.snapshot-head strong{color:var(--text);font-size:13.5px}
.bar-track{
  display:flex;height:8px;border-radius:99px;overflow:hidden;background:var(--surface-2);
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
  font:600 12.5px/1.2 inherit;padding:5px 11px;border-radius:99px;
  background:var(--surface-2);color:var(--text-2);border:1px solid var(--line);
  cursor:pointer;transition:all .15s;
}
.filter-pill:hover{border-color:var(--line-strong);background:var(--surface-hover)}
.filter-pill .swatch{width:7px;height:7px;border-radius:99px;display:inline-block;flex-shrink:0}
.filter-pill .cnt{color:var(--muted);font:700 12px/1 var(--mono)}
.filter-pill.active{
  border-color:var(--accent-solid);background:var(--accent-soft);color:var(--text);
}
.filter-pill.active .cnt{color:var(--accent)}

.deck-divider{border:0;border-top:1px solid var(--line);margin:12px 0}
.controls{
  display:grid;grid-template-columns:minmax(220px,1fr) auto auto;gap:8px;
  align-items:center;
}
.search-wrap{position:relative}
.search-input,.select-input{
  width:100%;background:var(--bg-subtle);color:var(--text);border:1px solid var(--line-strong);
  border-radius:9px;padding:8px 12px;font:14px/1.3 inherit;
  transition:border-color .15s,background .15s;
}
.search-input::placeholder{color:var(--muted);opacity:.85}
.search-input{padding-right:32px}
.search-input:focus,.select-input:focus{outline:none;border-color:var(--accent-solid);background:var(--bg)}
.search-clear{
  position:absolute;right:7px;top:50%;transform:translateY(-50%);
  background:transparent;border:0;color:var(--muted);font-size:18px;cursor:pointer;
  padding:2px 6px;display:none;
}
.search-clear.show{display:block}
.results-meta{
  display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px;
  font-size:13px;color:var(--muted);margin-top:10px;
}
.reset-btn{
  background:transparent;border:1px solid var(--line-strong);color:var(--text-2);
  border-radius:7px;padding:3px 9px;font:600 12px/1.2 inherit;cursor:pointer;display:none;
}
.reset-btn.show{display:inline-block}
.reset-btn:hover{border-color:var(--accent);color:var(--accent)}

.table-scroll{
  overflow-x:auto;border:1px solid var(--line);border-radius:14px;
  background:var(--surface);box-shadow:var(--shadow);
}
table{width:100%;border-collapse:collapse}
th,td{text-align:left;padding:11px 13px;border-bottom:1px solid var(--line);vertical-align:top;font-size:14px}
th{
  font-size:11.5px;font-weight:700;text-transform:uppercase;letter-spacing:.05em;
  color:var(--muted);background:var(--bg-subtle);white-space:nowrap;
}
th.sortable{cursor:pointer;user-select:none}
th.sortable:hover{color:var(--text)}
th.sortable::after{content:" ↕";opacity:.4;font-size:11px}
th.sortable[data-dir="asc"]::after{content:" ↑";opacity:1;color:var(--accent)}
th.sortable[data-dir="desc"]::after{content:" ↓";opacity:1;color:var(--accent)}
tbody tr{transition:background .12s}
tbody tr[data-href]{cursor:pointer}
tbody tr:hover{background:var(--surface-hover)}
tr:last-child td{border-bottom:0}
.col-rank{width:54px;color:var(--muted);font:600 12.5px/1.4 var(--mono)}
.col-net{min-width:155px}
.col-net a{font-weight:700;text-decoration:none;color:var(--text);display:inline-flex;align-items:center;gap:5px}
.col-net a .arrow{opacity:0;color:var(--accent);font-size:13px;transition:opacity .15s,transform .15s}
tbody tr:hover .col-net a{color:var(--accent)}
tbody tr:hover .col-net a .arrow{opacity:1;transform:translateX(2px)}
.ticker{display:inline-block;font:600 11.5px/1.2 var(--mono);color:var(--muted);margin-top:3px;letter-spacing:.03em}
.rank-inline{display:none;font:600 11px/1 var(--mono);color:var(--muted);margin-left:6px}
.col-status{white-space:nowrap}
.col-schemes{min-width:165px}
.col-summary{min-width:250px;color:var(--text-2);line-height:1.5}
.col-checked{white-space:nowrap;font:500 12.5px/1.4 var(--mono);color:var(--text-2)}
.src-mini{display:block;font:500 11.5px/1.3 system-ui,sans-serif;color:var(--muted);margin-top:3px}

.pill{
  display:inline-flex;align-items:center;gap:6px;white-space:nowrap;
  font-size:12px;font-weight:600;padding:3px 10px;border-radius:99px;
  border:1px solid currentColor;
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
  padding:3px 7px;border-radius:6px;background:var(--surface-2);
  border:1px solid var(--line-strong);color:var(--text-2);white-space:nowrap;
}
.scheme-tag.pq{
  color:var(--s-live_default);background:var(--s-live_default-bg);
  border-color:color-mix(in srgb,var(--s-live_default) 45%,transparent);font-weight:700;
}
.vuln-yes{color:var(--s-none);font-weight:600}
.vuln-no{color:var(--s-live_default);font-weight:600}

.muted{color:var(--muted)}
.card{
  background:var(--surface);border:1px solid var(--line);border-radius:14px;
  padding:20px 22px;margin:18px 0;
}
.card-accent{
  border-color:color-mix(in srgb,var(--accent-solid) 45%,var(--line));
  background:linear-gradient(135deg,color-mix(in srgb,var(--accent-soft) 75%,var(--surface)),var(--surface));
}
.card-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:18px;margin:18px 0}
.card-grid .card{margin:0}

.btn{
  display:inline-flex;align-items:center;justify-content:center;gap:8px;
  background:var(--accent-solid);color:#fff;text-decoration:none;font-weight:600;
  font-size:14.5px;padding:10px 18px;border-radius:10px;border:1px solid transparent;
  cursor:pointer;transition:background .15s,transform .1s;
}
.btn:hover{background:var(--accent-hover);color:#fff}
.btn-secondary{
  background:var(--surface-2);color:var(--text);border-color:var(--line-strong);
}
.btn-secondary:hover{background:var(--surface-hover);color:var(--text);border-color:var(--accent)}
.btn-row{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin-top:14px}

.alerts-box{
  display:grid;grid-template-columns:1.25fr 1fr;gap:18px;align-items:center;
  background:var(--surface);border:1px solid var(--line);border-radius:14px;
  padding:22px 24px;margin:24px 0;
}
.alerts-box h2{margin:0 0 6px;font-size:19px}
.alerts-box p{margin:0;color:var(--muted);font-size:14.5px}
.alerts-form{display:flex;flex-wrap:wrap;gap:8px}
.alerts-form input[type="email"]{
  flex:1 1 200px;background:var(--bg);color:var(--text);border:1px solid var(--line-strong);
  border-radius:10px;padding:10px 13px;font:14.5px/1.3 inherit;
}
.alerts-form input[type="email"]:focus{outline:none;border-color:var(--accent-solid)}
.alerts-meta{font-size:12.5px;color:var(--muted);margin-top:8px;width:100%}

.pro-banner{
  display:grid;grid-template-columns:1.35fr auto;gap:18px 24px;align-items:center;
  border-radius:14px;padding:22px 24px;margin:22px 0;
  border:1px solid color-mix(in srgb,var(--accent-solid) 45%,var(--line));
  background:linear-gradient(135deg,color-mix(in srgb,var(--accent-soft) 90%,var(--surface)),var(--surface));
}
.pro-banner h2{margin:0 0 8px;font-size:20px}
.pro-banner p{margin:0;color:var(--text-2);font-size:14.5px;max-width:58ch}
.pro-kicker{
  display:inline-block;font-size:11.5px;font-weight:700;text-transform:uppercase;
  letter-spacing:.08em;color:var(--accent);margin-bottom:6px;
}

.pricing-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:20px;margin:24px 0}
.price-card{
  background:var(--surface);border:1px solid var(--line);border-radius:16px;
  padding:26px;display:flex;flex-direction:column;justify-content:space-between;
}
.price-card.featured{
  border-color:var(--accent-solid);box-shadow:0 0 0 1px var(--accent-solid),var(--shadow);
}
.price-amount{font-size:38px;font-weight:800;letter-spacing:-.03em;margin:10px 0 4px;line-height:1.1}
.price-term{font-size:14px;color:var(--muted);font-weight:500}
.check-list{list-style:none;padding:0;margin:18px 0 22px}
.check-list li{padding:6px 0 6px 24px;position:relative;color:var(--text-2);font-size:14.5px}
.check-list li::before{
  content:"✓";position:absolute;left:0;top:6px;color:var(--s-live_default);font-weight:800;
}

.chain-top{
  display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:10px;
  margin-bottom:14px;font-size:14px;
}
.chain-meta-row{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
.rank-badge{
  font:600 12px/1.2 var(--mono);color:var(--text-2);background:var(--surface);
  border:1px solid var(--line);padding:4px 10px;border-radius:99px;
}
.copy-btn{
  background:var(--surface);border:1px solid var(--line-strong);color:var(--text-2);
  border-radius:8px;padding:5px 10px;font:600 12.5px/1.2 inherit;cursor:pointer;
}
.copy-btn:hover{border-color:var(--accent);color:var(--accent)}
.status-hero{border-left:4px solid var(--accent-solid)}
.status-hero.live_default{border-left-color:var(--s-live_default)}
.status-hero.live_optin{border-left-color:var(--s-live_optin)}
.status-hero.testing{border-left-color:var(--s-testing)}
.status-hero.planned{border-left-color:var(--s-planned)}
.status-hero.none{border-left-color:var(--s-none)}
.status-hero.unverified{border-left-color:var(--s-unverified)}

.facts li{margin-bottom:11px;color:var(--text-2)}
sup a{text-decoration:none;font-weight:600;padding:0 1px}
.sources{list-style:none;padding:0;margin:0}
.sources li{
  padding:10px 12px;border-bottom:1px solid var(--line);font-size:14.5px;border-radius:8px;
}
.sources li:last-child{border-bottom:0}
.sources li:target{background:var(--accent-soft)}
.src-badge{
  display:inline-block;font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.04em;
  padding:2px 7px;border-radius:6px;margin-left:6px;vertical-align:middle;
}
.src-badge.primary{color:var(--s-testing);background:var(--s-testing-bg)}
.src-badge.secondary{color:var(--muted);background:var(--surface-2);border:1px solid var(--line)}

.pager{
  display:flex;flex-wrap:wrap;justify-content:space-between;gap:12px;
  margin-top:28px;padding-top:18px;border-top:1px solid var(--line);font-size:14.5px;
}
.pager a{text-decoration:none;font-weight:600}
.pager a:hover{text-decoration:underline}

.kpi-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;margin:18px 0}
.kpi{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:15px}
.kpi .num{font:800 26px/1.1 var(--mono);letter-spacing:-.02em}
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
  background:var(--surface);border:1px solid var(--line);border-radius:12px;
  padding:14px 16px;overflow-x:auto;font-size:13px;line-height:1.5;
}
pre code{background:none;border:0;padding:0}

footer{
  border-top:1px solid var(--line);background:var(--bg-subtle);
  padding:28px 0 44px;color:var(--muted);font-size:13.5px;
}
footer p{margin:7px 0}
footer a{color:var(--text-2);text-decoration:none}
footer a:hover{color:var(--accent);text-decoration:underline}

@media (max-width:900px){
  .hero-grid{grid-template-columns:1fr;gap:14px}
  .hero-stats{grid-template-columns:repeat(4,1fr)}
  .controls{grid-template-columns:1fr 1fr}
  .search-wrap{grid-column:1 / -1}
  .alerts-box,.pro-banner{grid-template-columns:1fr}
}
@media (max-width:760px){
  .wrap{padding:0 14px}
  header.site{position:static}
  header.site .wrap{padding-top:10px;padding-bottom:10px;gap:8px 12px}
  nav.main-nav{gap:4px}
  nav.main-nav a{font-size:13px;padding:4px 7px}
  main{padding:16px 0 44px}
  .hero-stats{grid-template-columns:repeat(2,1fr)}
  .hstat{padding:8px 11px}
  .hstat .num{font-size:19px}
  .deck{padding:13px 14px}
  .controls{grid-template-columns:1fr}

  /* Responsive Card View for Tracker Table: zero horizontal scroll, zero clipped chips */
  .tracker-wrap{border:0;background:transparent;box-shadow:none;overflow:visible}
  #tracker-table,#tracker-table tbody{display:block;width:100%}
  #tracker-table thead{display:none}
  #tracker-table tbody tr[data-id]{
    display:grid;grid-template-columns:1fr auto;gap:8px 12px;
    background:var(--surface);border:1px solid var(--line);border-radius:13px;
    padding:14px;margin-bottom:10px;box-shadow:0 4px 16px rgba(0,0,0,.18);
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
  var pills = Array.prototype.slice.call(document.querySelectorAll('.filter-pill'));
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
      state.status = p.dataset.status;
      pills.forEach(function(x){
        var act = x === p;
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


def alerts_widget(cfg, depth=0, context="All 30 tracked networks"):
    up = "../" * depth
    action = (cfg.get("alerts_form_action") or "").strip()
    nl_url = (cfg.get("newsletter_url") or "").strip()
    email_field = (cfg.get("alerts_email_field") or "email").strip() or "email"
    if action.startswith("https://"):
        form_html = (
            f'<form class="alerts-form" action="{e(action)}" method="post" target="_blank">'
            f'<input type="email" name="{e(email_field)}" placeholder="you@example.com" aria-label="Email address" required>'
            f'<button class="btn" type="submit">Subscribe Free</button>'
            f'<div class="alerts-meta">100% free monthly technical briefing &middot; unsubscribe anytime &middot; '
            f'<a href="{up}feed.xml">RSS feed</a></div></form>'
        )
    elif nl_url.startswith("https://"):
        form_html = (
            f'<div class="btn-row" style="margin-top:0">'
            f'<a class="btn" href="{e(nl_url)}" target="_blank" rel="noopener">Subscribe Free</a>'
            f'<a class="btn btn-secondary" href="{up}newsletter.html">About the Briefing</a></div>'
            f'<div class="alerts-meta">100% free monthly digest &middot; unsubscribe anytime &middot; <a href="{up}feed.xml">RSS feed</a></div>'
        )
    else:
        form_html = (
            f'<form class="alerts-form" data-mailto-fallback="{e(cfg["contact_email"])}" data-mailto-context="{e(context)}">'
            f'<input type="email" name="email" placeholder="you@example.com" aria-label="Email address" required>'
            f'<button class="btn" type="submit">Join Free List</button>'
            f'<div class="alerts-meta">100% free monthly technical briefing &middot; unsubscribe anytime &middot; '
            f'<a href="{up}feed.xml">RSS feed</a></div></form>'
        )
    return (
        f'<section class="alerts-box" aria-label="Monthly technical newsletter">'
        f'<div><h2>Get the monthly Quantum Crypto Briefing</h2>'
        f'<p>A concise, primary-sourced monthly summary of post-quantum signature proposals, testnets, and status updates across all 30 tracked networks.</p></div>'
        f'<div>{form_html}</div></section>'
    )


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
        nav_link("guide.html", "Guide", "guide"),
        nav_link("methodology.html", "How we rate", "methodology"),
        nav_link("changelog.html", "Changes", "changelog"),
        nav_link("newsletter.html", "Newsletter", "newsletter", "nav-pro"),
        '<button id="theme-toggle" class="theme-btn" type="button" title="Toggle color theme">Light</button>',
    ])

    banner = (
        '<div class="notice"><strong>Preview build.</strong> Placeholders in config.json are not filled in yet. '
        'Do not publish this version.</div>'
    ) if preview else ""

    footer_items = [
        ("methodology.html", "How we rate"),
        ("compare.html", "Compare"),
        ("guide.html", "Exposure Guide"),
        ("newsletter.html", "Newsletter & Alerts"),
        ("sponsor.html", "Sponsor"),
        ("disclaimer.html", "Disclaimer"),
        ("terms.html", "Terms of Use"),
        ("privacy.html", "Privacy Policy"),
        ("corrections.html", "Corrections"),
        ("feed.xml", "RSS Feed"),
        ("api/v1/summary.json", "JSON Summary"),
    ]
    footer_links = " &middot; ".join(f'<a href="{up}{href}">{e(lbl)}</a>' for href, lbl in footer_items)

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
<footer><div class="wrap">
<p><strong>Educational information only. Not financial, investment, legal, or security advice.</strong> Ratings describe public technical information about transaction signatures only, not the value, safety, or legitimacy of any asset. Research is AI-assisted and may contain errors; check the cited sources.</p>
<p>Not affiliated with any project listed. Names are trademarks of their respective owners. Rated networks cannot sponsor this site.</p>
<p>{footer_links} &middot; <a href="{e(cfg['corrections_url'])}">Report an error</a></p>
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

    rows = []
    for idx, c in enumerate(ordered, 1):
        schemes = c.get("signature_schemes", [])
        has_pq = any(not s["quantum_vulnerable"] for s in schemes)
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
            f'<td class="col-rank">#{idx}</td>'
            f'<td class="col-net"><a href="chains/{e(c["id"])}.html">{e(c["name"])}<span class="arrow" aria-hidden="true">&rarr;</span></a>'
            f'<br><span class="ticker">{e(c["symbol"])}</span><span class="rank-inline">#{idx} vol</span></td>'
            f'<td class="col-status">{pill(c["status"])}</td>'
            f'<td class="col-schemes">{schemes_cell}</td>'
            f'<td class="col-summary">{e(c["status_summary"])}</td>'
            f'<td class="col-checked"><span>{e(c["last_checked"] or "-")}</span><span class="src-mini">{src_count} {src_word}</span></td>'
            f'</tr>'
        )

    counts = stats["counts"]
    total = max(stats["chain_count"], 1)
    vuln_default = stats["chain_count"] - counts["live_default"]
    bar_segs = "".join(
        f'<div class="bar-seg {s}" style="width:{(counts[s] / total) * 100:.2f}%" '
        f'title="{e(STATUS_LABELS[s])}: {counts[s]} of {stats["chain_count"]} ({round(counts[s] / total * 100)}%)"></div>'
        for s in STATUSES if counts[s]
    )
    filter_buttons = [
        f'<button type="button" class="filter-pill active" data-status="all" aria-pressed="true">'
        f'All <span class="cnt">{stats["chain_count"]}</span></button>'
    ]
    for s in STATUSES:
        if counts[s]:
            filter_buttons.append(
                f'<button type="button" class="filter-pill" data-status="{s}" aria-pressed="false">'
                f'<span class="swatch" style="background:var(--s-{s})"></span>'
                f'{e(STATUS_LABELS[s])} <span class="cnt">{counts[s]}</span></button>'
            )

    body = f"""<section class="hero-grid" aria-label="Overview">
  <div>
    <div class="eyebrow"><span class="dot"></span><span class="eyebrow-txt">Updated {e(stats['last_updated'])} &middot; Zero Paid Ratings &middot; Primary-Sourced</span></div>
    <h1>{vuln_default} of {stats['chain_count']} top blockchains still rely on quantum-vulnerable signatures by default.</h1>
    <p class="lead">Independent post-quantum transaction signature tracker. Every claim links to public docs, code, or proposals. <a href="methodology.html">How we rate</a>.</p>
  </div>
  <div class="hero-stats" aria-label="Key dataset figures">
    <div class="hstat"><div class="num">{stats['chain_count']}</div><div class="lbl">Networks tracked</div></div>
    <div class="hstat"><div class="num em">{stats['live_total_count']}</div><div class="lbl">Mainnet PQ ({counts['live_default']} def, {counts['live_optin']} opt-in)</div></div>
    <div class="hstat"><div class="num">{stats['pq_scheme_chain_count']}</div><div class="lbl">Live or testnet PQ schemes</div></div>
    <div class="hstat"><div class="num">{stats['source_count']}</div><div class="lbl">Cited sources ({stats['primary_source_count']} primary)</div></div>
  </div>
</section>

<section class="deck" aria-label="Filter and search controls">
  <div class="snapshot-head">
    <strong>Readiness breakdown</strong>
    <span>Click a status pill to filter &middot; click any row for full citations</span>
  </div>
  <div class="bar-track" role="img" aria-label="Distribution of readiness statuses across {stats['chain_count']} networks">{bar_segs}</div>
  <div class="filter-pills">{''.join(filter_buttons)}</div>
  <hr class="deck-divider">
  <div class="controls" aria-label="Search and sort controls">
    <div class="search-wrap">
      <input id="tracker-search" class="search-input" type="search" placeholder="Search network, ticker, or scheme (Bitcoin, XMSS, Falcon, Ed25519)..." aria-label="Search networks">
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
    <button id="reset-filters" class="reset-btn" type="button">Reset filters</button>
  </div>
</section>

<div class="table-scroll tracker-wrap">
  <table id="tracker-table">
    <thead>
      <tr>
        <th class="sortable th-rank" data-sort="rank" title="Ordered by 30-day average daily trading volume (CoinGecko)">Vol #</th>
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

<p class="muted" style="margin-top:14px">{order_note}</p>
<p class="muted">Statuses describe transaction signatures only. They are not ratings of any asset's value or safety. See the <a href="disclaimer.html">Disclaimer</a>.</p>

{alerts_widget(cfg, depth=0)}

<section class="pro-banner" aria-label="Compare networks and free monthly briefing">
  <div>
    <span class="pro-kicker">Free Tools &amp; Monthly Briefing</span>
    <h2>Compare blockchains side by side or read the free monthly briefing</h2>
    <p>Put up to 4 networks head-to-head on signature schemes and primary sources, or subscribe free for monthly status roundups and plain-English explanations when major quantum papers hit the news.</p>
  </div>
  <div class="btn-row" style="margin-top:0">
    <a class="btn" href="compare.html">Compare Networks</a>
    <a class="btn btn-secondary" href="newsletter.html">Free Monthly Briefing</a>
  </div>
</section>

<section aria-label="Frequently asked questions">
  <h2>Quick answers</h2>
  <div class="card">
    <h3 style="margin-top:0">Which blockchains are quantum resistant by default today?</h3>
    <p class="muted">As of {e(stats['last_updated'])}, only <strong>Quantum Resistant Ledger (QRL)</strong> uses post-quantum signatures (XMSS) by default across all ordinary mainnet transactions. Three additional tracked networks—<strong>NEAR Protocol</strong> (ML-DSA-65), <strong>Algorand</strong> (Falcon-1024), and <strong>Starknet</strong> (Falcon-512)—offer opt-in post-quantum accounts on mainnet.</p>
    <h3>Are Bitcoin and Ethereum quantum resistant?</h3>
    <p class="muted">Not yet. Both <a href="chains/bitcoin.html">Bitcoin</a> (ECDSA and Schnorr on secp256k1) and <a href="chains/ethereum.html">Ethereum</a> (ECDSA on secp256k1) currently rely on elliptic-curve transaction signatures and are rated <strong>Planned</strong> based on public draft proposals (such as BIP-360/361) and official roadmap items.</p>
    <h3>How are these ratings verified?</h3>
    <p class="muted" style="margin-bottom:0">Every factual claim links directly to public sources ({stats['source_count']} total references, including {stats['primary_source_count']} primary docs, code repositories, and formal proposals). See <a href="methodology.html">How we rate</a> for full criteria.</p>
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

    cmp_ids = ",".join(dict.fromkeys([c["id"], "bitcoin", "ethereum", "qrl"]))
    body = f"""<div class="wrap-narrow">
<div class="chain-top">
  <a href="../index.html">&larr; All networks</a>
  <div class="chain-meta-row">{rank_badge}<button id="copy-page-link" class="copy-btn" type="button">Copy link</button></div>
</div>
<h1>{e(c['name'])} <span class="muted" style="font-weight:500">{e(c['symbol'])}</span></h1>
<div class="card status-hero {e(c['status'])}">
  <p style="margin-top:0;margin-bottom:10px">{pill(c['status'])}</p>
  <p style="font-size:16.5px;color:var(--text)">{e(c['status_summary'])}</p>
  <p class="muted" style="margin-bottom:0;font-size:14px">Last checked: <strong>{e(c['last_checked'] or 'not yet')}</strong> &middot; {len(c['sources'])} cited sources ({primaries} primary, {secondaries} secondary) &middot; <a href="../methodology.html">What this status means</a></p>
</div>
{schemes_html}{facts_html}{sources_html}{log_html}

{alerts_widget(cfg, depth=1, context=f"{c['name']} ({c['symbol']}) and top-30 networks")}

<div class="card-grid">
  <div class="card">
    <h3 style="margin-top:0">See an error or new source?</h3>
    <p class="muted" style="margin-bottom:12px">Primary documentation, code, or formal proposals help keep this page accurate.</p>
    <a class="btn btn-secondary" href="{e(cfg['corrections_url'])}">Report a correction</a>
  </div>
  <div class="card">
    <h3 style="margin-top:0">Compare {e(c['name'])} side by side</h3>
    <p class="muted" style="margin-bottom:12px">Compare {e(c['name'])}'s signature scheme and status against Bitcoin, Ethereum, QRL, or any other tracked network.</p>
    <a class="btn" href="../compare.html?chains={e(cmp_ids)}">Open Comparison Tool</a>
  </div>
</div>

<p class="muted" style="font-size:14px">This page describes public technical information about {e(c['name'])}'s transaction signatures. It is not a rating of the asset's value, safety, or legitimacy, and not investment advice.</p>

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
<p><a href="newsletter.html">&larr; Back to Newsletter</a></p>
<div class="eyebrow"><span class="dot"></span>Briefing Excerpt &middot; 3 of {stats['chain_count']} Networks &middot; As of {e(stats['last_updated'])}</div>
<h1>Monthly Briefing Sample Excerpt</h1>
<p class="lead">This excerpt shows 3 of the {stats['chain_count']} network dossiers compiled directly from our primary-source dataset ({stats['source_count']} cited sources across all {stats['chain_count']} networks).</p>

<div class="kpi-grid">
  <div class="kpi"><div class="num">{stats['chain_count']}</div><div class="lbl">Networks tracked</div></div>
  <div class="kpi"><div class="num">{stats['source_count']}</div><div class="lbl">Verified source URLs</div></div>
  <div class="kpi"><div class="num">{stats['primary_source_count']}</div><div class="lbl">Primary docs / BIPs / code</div></div>
  <div class="kpi"><div class="num">Free</div><div class="lbl">Public tracker &amp; JSON</div></div>
</div>

<h2>Sample Network Dossiers (3 of {stats['chain_count']})</h2>
{''.join(cards)}

<div class="card card-accent">
  <h2 style="margin-top:0">Follow all {stats['chain_count']} networks for free</h2>
  <p>Subscribe to our free monthly Quantum Crypto Briefing for status roundups and plain-English quantum research summaries, or follow directly via RSS.</p>
  <div class="btn-row">
    <a class="btn" href="newsletter.html">Subscribe Free</a>
    <a class="btn btn-secondary" href="api/v1/summary.json">Inspect Public JSON Summary</a>
  </div>
</div>
</div>"""
    return layout(
        f"Sample Report Preview | {cfg['site_name']}", body, cfg, 0, preview,
        description="Free 3-network sample excerpt of the Quantum Crypto Readiness monthly briefing and dataset.",
        rel_url="sample-report.html", active_nav="newsletter"
    )


def build_compare(chains, vol, stats, cfg, preview):
    ordered = ordered_chains(chains, vol)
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
    opt_empty = '<option value="">— None —</option>' + opts_html
    data_json = json.dumps(data).replace("</", "<\\/")

    compare_js = f"""<script>
(function(){{
  var DATA = {data_json};
  var sels = [0,1,2,3].map(function(i){{ return document.getElementById('cmp-sel-' + i); }});
  var out = document.getElementById('cmp-output');
  var shareBtn = document.getElementById('cmp-copy-url');

  function esc(s){{
    return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
  }}

  function setDefaults(ids){{
    sels.forEach(function(sel, i){{ sel.value = (ids[i] && DATA[ids[i]]) ? ids[i] : ''; }});
  }}

  function render(pushUrl){{
    var chosen = [];
    sels.forEach(function(sel){{
      var v = sel.value;
      if(v && DATA[v] && chosen.indexOf(v) === -1) chosen.push(v);
    }});
    if(pushUrl && window.history && window.history.replaceState){{
      var u = new URL(window.location.href);
      if(chosen.length) u.searchParams.set('chains', chosen.join(','));
      else u.searchParams.delete('chains');
      window.history.replaceState(null, '', u.toString());
    }}
    if(!chosen.length){{
      out.innerHTML = '<div class="card muted">Select at least one network above to compare technical specifications.</div>';
      return;
    }}
    var cols = chosen.map(function(id){{ return DATA[id]; }});
    var head = '<tr><th style="width:170px">Field</th>' + cols.map(function(c){{
      return '<th><a href="chains/' + esc(c.id) + '.html" style="color:var(--text);text-decoration:none;font-size:14px;text-transform:none;letter-spacing:0">' +
        esc(c.name) + '</a> <span class="muted">(' + esc(c.symbol) + ')</span></th>';
    }}).join('') + '</tr>';

    function row(label, fn){{
      return '<tr><td><strong>' + label + '</strong></td>' + cols.map(function(c){{ return '<td>' + fn(c) + '</td>'; }}).join('') + '</tr>';
    }}

    var rows = [
      row('Status', function(c){{ return '<span class="pill ' + esc(c.status) + '">' + esc(c.status_label) + '</span>'; }}),
      row('30d Volume Rank', function(c){{ return '#' + c.rank + ' of {stats["chain_count"]}'; }}),
      row('Post-quantum scheme active/testing?', function(c){{
        return c.has_pq ? '<span class="vuln-no">Yes</span>' : '<span class="vuln-yes">No (classical only)</span>';
      }}),
      row('Signature Schemes', function(c){{
        return '<div class="scheme-list">' + c.schemes.map(function(s){{
          var cls = s.vuln ? 'scheme-tag' : 'scheme-tag pq';
          var pre = s.vuln ? '' : 'PQ · ';
          return '<span class="' + cls + '" title="' + esc(s.full) + '">' + pre + esc(s.short) + '</span>';
        }}).join('') + '</div>';
      }}),
      row('Technical Summary', function(c){{ return '<span style="color:var(--text-2)">' + esc(c.summary) + '</span>'; }}),
      row('Cited Sources', function(c){{
        return c.sources_total + ' total <span class="muted">(' + c.sources_primary + ' primary, ' + c.sources_secondary + ' secondary)</span>';
      }}),
      row('Last Checked', function(c){{ return '<span style="white-space:nowrap">' + esc(c.last_checked) + '</span>'; }}),
      row('Full Sourced Page', function(c){{ return '<a href="chains/' + esc(c.id) + '.html">Read ' + esc(c.name) + ' dossier &rarr;</a>'; }})
    ].join('');

    out.innerHTML = '<div class="table-scroll"><table><thead>' + head + '</thead><tbody>' + rows + '</tbody></table></div>';
  }}

  var params = new URLSearchParams(window.location.search);
  var raw = (params.get('chains') || '').split(',').map(function(x){{ return x.trim().toLowerCase(); }}).filter(function(x){{ return !!DATA[x]; }});
  var unique = [];
  raw.forEach(function(x){{ if(unique.indexOf(x) === -1) unique.push(x); }});
  setDefaults(unique.length ? unique.slice(0, 4) : ['bitcoin', 'ethereum', 'solana', 'qrl']);
  render(false);

  sels.forEach(function(sel){{ sel.addEventListener('change', function(){{ render(true); }}); }});
  document.querySelectorAll('[data-preset]').forEach(function(btn){{
    btn.addEventListener('click', function(){{
      setDefaults(btn.getAttribute('data-preset').split(','));
      render(true);
    }});
  }});
  if(shareBtn){{
    shareBtn.addEventListener('click', function(){{
      if(navigator.clipboard){{
        navigator.clipboard.writeText(window.location.href).then(function(){{
          var old = shareBtn.textContent;
          shareBtn.textContent = 'Copied comparison link';
          setTimeout(function(){{ shareBtn.textContent = old; }}, 1800);
        }});
      }}
    }});
  }}
}})();
</script>"""

    body = f"""<div class="eyebrow"><span class="dot"></span>Impersonal Technical Lookup &middot; 100% Client-Side &middot; Shareable URL</div>
<h1>Compare Blockchains Side by Side</h1>
<p class="lead">Select up to 4 of the {stats['chain_count']} tracked networks to compare transaction signature schemes, post-quantum readiness status, and primary-source coverage directly.</p>

<section class="snapshot" aria-label="Comparison controls">
  <div class="snapshot-head">
    <strong>Quick presets</strong>
    <button id="cmp-copy-url" class="copy-btn" type="button">Copy comparison link</button>
  </div>
  <div class="filter-pills" style="margin-bottom:16px">
    <button type="button" class="filter-pill" data-preset="bitcoin,ethereum,solana,qrl">BTC vs ETH vs SOL vs QRL</button>
    <button type="button" class="filter-pill" data-preset="qrl,near,algorand,starknet">All 4 Mainnet PQ Networks</button>
    <button type="button" class="filter-pill" data-preset="bitcoin,bitcoin-cash,litecoin,dogecoin">Bitcoin UTXO Family</button>
    <button type="button" class="filter-pill" data-preset="monero,zcash,bitcoin,ethereum">Privacy vs BTC &amp; ETH</button>
  </div>
  <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:10px">
    <select id="cmp-sel-0" class="select-input" aria-label="Network 1">{opts_html}</select>
    <select id="cmp-sel-1" class="select-input" aria-label="Network 2">{opt_empty}</select>
    <select id="cmp-sel-2" class="select-input" aria-label="Network 3">{opt_empty}</select>
    <select id="cmp-sel-3" class="select-input" aria-label="Network 4">{opt_empty}</select>
  </div>
</section>

<div id="cmp-output"></div>

<p class="muted" style="margin-top:14px">Technical comparison of public transaction signature data only. Not financial, investment, legal, or security advice. See our <a href="disclaimer.html">Disclaimer</a>.</p>

{alerts_widget(cfg, depth=0, context="Network comparisons and status alerts")}
{compare_js}"""

    return layout(
        f"Compare Networks | {cfg['site_name']}", body, cfg, 0, preview,
        description="Compare post-quantum signature readiness, cryptographic schemes, and primary sources across up to 4 blockchains side by side.",
        rel_url="compare.html", active_nav="compare"
    )


def build_rss(chains, cfg):
    base = cfg.get("site_url", "").rstrip("/")
    entries = [(x["date"], c, x["change"]) for c in chains.values() for x in c["changelog"]]
    entries.sort(key=lambda t: (t[0], t[1]["name"]), reverse=True)
    items = []
    for d, c, ch in entries[:50]:
        dt_obj = dt.datetime.fromisoformat(d).replace(tzinfo=dt.timezone.utc)
        pub = email.utils.format_datetime(dt_obj)
        link = f"{base}/chains/{c['id']}.html" if base else f"chains/{c['id']}.html"
        guid = f"{c['id']}-{d}-{abs(hash(ch)) % 100000}"
        items.append(
            f"<item><title>{e(c['name'])} ({e(c['symbol'])}): {e(STATUS_LABELS[c['status']])}</title>"
            f"<link>{e(link)}</link><guid isPermaLink=\"false\">{e(guid)}</guid>"
            f"<pubDate>{pub}</pubDate><description>{e(ch)} — {e(c['status_summary'])}</description></item>"
        )
    now_rfc = email.utils.format_datetime(dt.datetime.now(dt.timezone.utc))
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>\n'
        f'<title>{e(cfg["site_name"])} — Change Log</title>\n'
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
        "newsletter_url": f"{base}/newsletter.html" if base else "newsletter.html",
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
        f"- [Compare Networks]({base}/compare.html): Side-by-side technical comparison of up to 4 blockchains.",
        f"- [Quantum Exposure Guide]({base}/guide.html): Plain-English explanation of Shor vs. Grover, exposed public keys, and NIST PQC schemes.",
        f"- [How We Rate]({base}/methodology.html): Evidence rules, status definitions, and independence policy.",
        f"- [Change Log]({base}/changelog.html): Chronological log of rating updates.",
        f"- [Public JSON Summary]({base}/api/v1/summary.json): Machine-readable summary of all {stats['chain_count']} networks.",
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
    vol = load_volume_order()
    stats = compute_stats(chains)
    ordered = ordered_chains(chains, vol)

    if DIST.exists():
        shutil.rmtree(DIST)
    (DIST / "chains").mkdir(parents=True)
    (DIST / "api" / "v1").mkdir(parents=True)

    (DIST / "styles.css").write_text(CSS.strip() + "\n", encoding="utf-8")
    (DIST / "index.html").write_text(build_index(chains, vol, stats, cfg, preview), encoding="utf-8")
    (DIST / "compare.html").write_text(build_compare(chains, vol, stats, cfg, preview), encoding="utf-8")
    (DIST / "changelog.html").write_text(build_changelog(chains, cfg, preview), encoding="utf-8")
    (DIST / "sample-report.html").write_text(build_sample_report(chains, vol, stats, cfg, preview), encoding="utf-8")

    for idx, c in enumerate(ordered):
        prev_c = ordered[idx - 1] if idx > 0 else None
        next_c = ordered[idx + 1] if idx + 1 < len(ordered) else None
        (DIST / "chains" / f"{c['id']}.html").write_text(
            build_chain(c, idx + 1, prev_c, next_c, cfg, preview), encoding="utf-8"
        )

    for slug, label, desc in PAGES:
        raw = (ROOT / "content" / f"{slug}.html").read_text(encoding="utf-8")
        content = f'<div class="wrap-narrow">{fill(raw, cfg, stats)}</div>'
        (DIST / f"{slug}.html").write_text(
            layout(f"{label} | {cfg['site_name']}", content, cfg, 0, preview,
                   description=desc, rel_url=f"{slug}.html", active_nav=slug),
            encoding="utf-8",
        )

    (DIST / "feed.xml").write_text(build_rss(chains, cfg), encoding="utf-8")
    (DIST / "llms.txt").write_text(build_llms_txt(chains, vol, stats, cfg), encoding="utf-8")
    (DIST / "api" / "v1" / "summary.json").write_text(
        json.dumps(build_public_json(chains, vol, stats, cfg), indent=2) + "\n", encoding="utf-8"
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
            ["index.html", "compare.html", "changelog.html", "sample-report.html"]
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
