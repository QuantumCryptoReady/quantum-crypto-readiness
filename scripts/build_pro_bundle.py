"""Builds the sellable Pro Report & Full Dataset bundle into pro-bundle/ (gitignored).

Outputs:
  - Quantum-Crypto-Readiness-Briefing-YYYY-MM-DD.html  (print-to-PDF executive briefing)
  - quantum-crypto-readiness-30-networks.csv           (Excel / Google Sheets ready)
  - quantum-crypto-readiness-full.json                 (complete normalized dataset)
  - README-LICENSE.txt                                 (buyer license & disclaimers)
  - quantum-crypto-readiness-pro-YYYY-MM-DD.zip        (ready to upload to Lemon Squeezy / Gumroad)

Usage:
  python scripts/build_pro_bundle.py
"""
import collections
import csv
import datetime as dt
import html
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "pro-bundle"
sys.path.insert(0, str(ROOT / "scripts"))

from build import STATUS_LABELS, compute_stats, load_config, load_volume_order, ordered_chains, short_scheme_label  # noqa: E402
from validate import STATUSES, load_chains  # noqa: E402

e = html.escape

REPORT_CSS = """
@page { size: letter; margin: 0.65in 0.65in 0.7in; }
* { box-sizing: border-box; }
body {
  margin: 0; color: #0f172a; background: #f1f5f9;
  font: 14px/1.6 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
}
.sheet {
  max-width: 960px; margin: 24px auto; background: #ffffff;
  padding: 44px 48px; border: 1px solid #e2e8f0; border-radius: 12px;
  box-shadow: 0 10px 30px rgba(15,23,42,.08);
}
.cover {
  background: linear-gradient(135deg, #0b0e14 0%, #151c2c 100%);
  color: #f8fafc; padding: 36px 40px; border-radius: 12px; margin-bottom: 28px;
}
.cover .kicker {
  font-size: 11px; text-transform: uppercase; letter-spacing: .12em;
  color: #818cf8; font-weight: 700; margin-bottom: 10px;
}
.cover h1 { margin: 0 0 10px; font-size: 30px; line-height: 1.15; letter-spacing: -.02em; }
.cover p { margin: 0; color: #cbd5e1; font-size: 15px; max-width: 66ch; }
.cover-meta {
  display: flex; flex-wrap: wrap; gap: 18px; margin-top: 22px; padding-top: 16px;
  border-top: 1px solid rgba(148,163,184,.22); font-size: 12.5px; color: #94a3b8;
}
.cover-meta strong { color: #f8fafc; }
h2 { font-size: 20px; margin: 30px 0 12px; padding-bottom: 6px; border-bottom: 2px solid #e2e8f0; color: #0f172a; }
h3 { font-size: 15.5px; margin: 16px 0 6px; color: #0f172a; }
.kpis { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin: 16px 0 22px; }
.kpi { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 10px; padding: 14px 16px; }
.kpi .num { font-size: 26px; font-weight: 800; color: #0f172a; line-height: 1.1; }
.kpi .lbl { font-size: 12px; color: #64748b; margin-top: 4px; font-weight: 600; }
.bar { display: flex; height: 12px; border-radius: 99px; overflow: hidden; gap: 2px; margin: 10px 0 14px; }
.seg-live_default { background: #059669; }
.seg-live_optin { background: #0d9488; }
.seg-testing { background: #2563eb; }
.seg-planned { background: #d97706; }
.seg-none { background: #dc2626; }
.seg-unverified { background: #64748b; }
.legend { display: flex; flex-wrap: wrap; gap: 14px; font-size: 12.5px; color: #334155; margin-bottom: 16px; }
.dot { display: inline-block; width: 9px; height: 9px; border-radius: 99px; margin-right: 5px; }
table { width: 100%; border-collapse: collapse; margin: 12px 0 18px; font-size: 12.5px; }
th, td { text-align: left; padding: 8px 9px; border-bottom: 1px solid #e2e8f0; vertical-align: top; }
th { background: #f8fafc; font-size: 11px; text-transform: uppercase; letter-spacing: .04em; color: #475569; }
.pill {
  display: inline-block; white-space: nowrap; font-size: 11px; font-weight: 700;
  padding: 2px 8px; border-radius: 99px; border: 1px solid currentColor;
}
.pill.live_default { color: #059669; background: #ecfdf5; }
.pill.live_optin { color: #0d9488; background: #f0fdfa; }
.pill.testing { color: #2563eb; background: #eff6ff; }
.pill.planned { color: #b45309; background: #fffbeb; }
.pill.none { color: #dc2626; background: #fef2f2; }
.pill.unverified { color: #64748b; background: #f8fafc; }
.dossier {
  border: 1px solid #e2e8f0; border-left: 4px solid #6366f1; border-radius: 10px;
  padding: 16px 18px; margin: 14px 0; break-inside: avoid;
}
.dossier.live_default { border-left-color: #059669; }
.dossier.live_optin { border-left-color: #0d9488; }
.dossier.testing { border-left-color: #2563eb; }
.dossier.planned { border-left-color: #d97706; }
.dossier.none { border-left-color: #dc2626; }
.dossier-head { display: flex; justify-content: space-between; align-items: center; gap: 10px; margin-bottom: 8px; }
.dossier-head h3 { margin: 0; font-size: 16px; }
.facts { margin: 8px 0 10px; padding-left: 18px; }
.facts li { margin-bottom: 5px; }
.srcs { margin: 6px 0 0; padding-left: 18px; font-size: 12px; color: #475569; }
.srcs a { color: #4f46e5; word-break: break-all; }
.note {
  background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 10px;
  padding: 14px 16px; font-size: 12.5px; color: #475569; margin-top: 20px;
}
.print-tip {
  background: #eef2ff; border: 1px solid #c7d2fe; color: #312e81;
  border-radius: 10px; padding: 10px 14px; font-size: 13px; margin-bottom: 18px;
}
.page-break { page-break-before: always; }
@media print {
  body { background: #fff; }
  .sheet { max-width: none; margin: 0; padding: 0; border: 0; box-shadow: none; }
  .print-tip { display: none; }
  .cover { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
  .pill, .bar div, .kpi { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
}
"""


def classify_scheme_family(name, vulnerable):
    low = name.lower()
    if not vulnerable:
        if "xmss" in low:
            return ("XMSS (Hash-based, RFC 8391)", False)
        if "ml-dsa" in low:
            return ("ML-DSA / Dilithium (Lattice, FIPS 204)", False)
        if "falcon" in low:
            return ("Falcon / FN-DSA (Lattice)", False)
        if "winternitz" in low:
            return ("Winternitz One-Time Signatures (Hash-based)", False)
        return (short_scheme_label(name), False)
    families = []
    if "ecdsa" in low or "secp256k1" in low or "p-256" in low:
        families.append(("ECDSA / secp256k1 / P-256 (Elliptic-curve)", True))
    if "ed25519" in low or "sr25519" in low:
        families.append(("Ed25519 / sr25519 (Edwards-curve)", True))
    if "schnorr" in low:
        families.append(("Schnorr (secp256k1)", True))
    if "bls" in low:
        families.append(("BLS Pairings", True))
    if "redpallas" in low or "redjubjub" in low:
        families.append(("RedPallas / RedJubjub (Shielded ECC)", True))
    if "threshold" in low:
        families.append(("Threshold Elliptic-Curve (Chain-Key)", True))
    if not families:
        families.append(("Elliptic-Curve Signatures (General)", True))
    return families


def build_algorithm_matrix(ordered):
    groups = collections.defaultdict(lambda: {"vulnerable": True, "networks": []})
    for c in ordered:
        seen_for_chain = set()
        for s in c["signature_schemes"]:
            res = classify_scheme_family(s["name"], s["quantum_vulnerable"])
            items = [res] if isinstance(res, tuple) else res
            for fam, vuln in items:
                if fam in seen_for_chain:
                    continue
                seen_for_chain.add(fam)
                groups[fam]["vulnerable"] = vuln
                groups[fam]["networks"].append(f"{c['name']} ({c['symbol']})")
    return sorted(groups.items(), key=lambda kv: (kv[1]["vulnerable"], -len(kv[1]["networks"]), kv[0]))


def write_csv(ordered, cfg, path):
    base = cfg.get("site_url", "").rstrip("/")
    fieldnames = [
        "volume_rank", "id", "name", "symbol", "status", "status_label",
        "has_post_quantum_scheme", "classical_schemes", "post_quantum_schemes",
        "primary_sources", "secondary_sources", "total_sources", "facts_count",
        "last_checked", "status_summary", "page_url",
    ]
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for idx, c in enumerate(ordered, 1):
            classical = [s["name"] for s in c["signature_schemes"] if s["quantum_vulnerable"]]
            pq = [s["name"] for s in c["signature_schemes"] if not s["quantum_vulnerable"]]
            prim = sum(1 for s in c["sources"] if s["type"] == "primary")
            sec = len(c["sources"]) - prim
            w.writerow({
                "volume_rank": idx,
                "id": c["id"],
                "name": c["name"],
                "symbol": c["symbol"],
                "status": c["status"],
                "status_label": STATUS_LABELS[c["status"]],
                "has_post_quantum_scheme": "TRUE" if pq else "FALSE",
                "classical_schemes": "; ".join(classical),
                "post_quantum_schemes": "; ".join(pq),
                "primary_sources": prim,
                "secondary_sources": sec,
                "total_sources": len(c["sources"]),
                "facts_count": len(c["facts"]),
                "last_checked": c["last_checked"],
                "status_summary": c["status_summary"],
                "page_url": f"{base}/chains/{c['id']}.html" if base else f"chains/{c['id']}.html",
            })


def write_full_json(ordered, vol, stats, algo_matrix, cfg, path):
    base = cfg.get("site_url", "").rstrip("/")
    payload = {
        "schema_version": "1.0-pro",
        "edition_date": stats["last_updated"],
        "publisher": cfg["operator_name"],
        "site_url": base,
        "disclaimer": (
            "Educational technical information about blockchain transaction signatures only. "
            "Not financial, investment, legal, or security advice."
        ),
        "volume_reference": vol,
        "summary": {
            "total_networks": stats["chain_count"],
            "total_sources": stats["source_count"],
            "primary_sources": stats["primary_source_count"],
            "total_facts": stats["fact_count"],
            "networks_with_post_quantum_scheme": stats["pq_scheme_chain_count"],
            "counts_by_status": stats["counts"],
        },
        "algorithm_landscape": [
            {"family": fam, "quantum_vulnerable": info["vulnerable"], "network_count": len(info["networks"]), "networks": info["networks"]}
            for fam, info in algo_matrix
        ],
        "networks": [
            {"volume_rank": idx, "page_url": f"{base}/chains/{c['id']}.html" if base else "", **c}
            for idx, c in enumerate(ordered, 1)
        ],
    }
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def write_html_report(ordered, vol, stats, algo_matrix, cfg, path):
    counts = stats["counts"]
    total = max(stats["chain_count"], 1)
    bar_html = "".join(
        f'<div class="seg-{s}" style="width:{(counts[s] / total) * 100:.2f}%"></div>'
        for s in STATUSES if counts[s]
    )
    legend_html = "".join(
        f'<span><span class="dot seg-{s}"></span><strong>{e(STATUS_LABELS[s])}:</strong> {counts[s]} ({round(counts[s] / total * 100)}%)</span>'
        for s in STATUSES if counts[s]
    )

    algo_rows = "".join(
        f'<tr><td><strong>{e(fam)}</strong></td>'
        f'<td>{"Quantum-vulnerable" if info["vulnerable"] else "Post-quantum"}</td>'
        f'<td>{len(info["networks"])}</td>'
        f'<td>{e(", ".join(info["networks"]))}</td></tr>'
        for fam, info in algo_matrix
    )

    matrix_rows = []
    for idx, c in enumerate(ordered, 1):
        schemes = ", ".join(short_scheme_label(s["name"]) for s in c["signature_schemes"])
        prim = sum(1 for s in c["sources"] if s["type"] == "primary")
        matrix_rows.append(
            f'<tr><td>{idx}</td><td><strong>{e(c["name"])}</strong> ({e(c["symbol"])})</td>'
            f'<td><span class="pill {e(c["status"])}">{e(STATUS_LABELS[c["status"]])}</span></td>'
            f'<td>{e(schemes)}</td><td>{len(c["sources"])} ({prim}p)</td><td>{e(c["status_summary"])}</td></tr>'
        )

    no_primary = [c["name"] for c in ordered if c["status"] in ("live_default", "live_optin", "testing") and not any(s["type"] == "primary" for s in c["sources"])]
    primary_note = (
        f'Primary-source audit note: {", ".join(no_primary)} currently rely on secondary reporting while in Testing and are flagged for official primary documentation on the next review cycle.'
        if no_primary else "All live and testing networks currently cite at least one official primary source."
    )

    dossiers = []
    for idx, c in enumerate(ordered, 1):
        schemes_str = "; ".join(
            f'{s["name"]} [{"Vulnerable" if s["quantum_vulnerable"] else "Post-quantum"}]'
            for s in c["signature_schemes"]
        )
        facts_li = "".join(f"<li>{e(f['text'])}</li>" for f in c["facts"])
        srcs_li = "".join(
            f'<li>[{i+1}] <a href="{e(s["url"])}">{e(s["title"])}</a> — {e(s["publisher"])} ({e(s["type"])}, accessed {e(s["accessed"])})</li>'
            for i, s in enumerate(c["sources"])
        )
        dossiers.append(
            f'<div class="dossier {e(c["status"])}">'
            f'<div class="dossier-head"><h3>#{idx} &middot; {e(c["name"])} ({e(c["symbol"])})</h3>'
            f'<span class="pill {e(c["status"])}">{e(STATUS_LABELS[c["status"]])}</span></div>'
            f'<p style="margin:0 0 6px"><strong>Summary:</strong> {e(c["status_summary"])}</p>'
            f'<p style="margin:0 0 6px;font-size:12.5px;color:#334155"><strong>Signature schemes:</strong> {e(schemes_str)}</p>'
            f'<ul class="facts">{facts_li}</ul>'
            f'<ol class="srcs">{srcs_li}</ol>'
            f'</div>'
        )

    vol_note = f'Ordered by 30-day average daily trading volume (CoinGecko, as of {vol["as_of"]}).' if vol else ""
    doc = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(cfg['site_name'])} — Quarterly Executive Briefing ({e(stats['last_updated'])})</title>
<style>{REPORT_CSS}</style></head>
<body><div class="sheet">
  <div class="print-tip"><strong>PDF Export Tip:</strong> Press <code>Ctrl+P</code> (or <code>Cmd+P</code>) and choose <strong>Save as PDF</strong> with <em>Background graphics</em> enabled for a clean boardroom PDF.</div>

  <div class="cover">
    <div class="kicker">Independent Technical Research Briefing &middot; Pro Edition</div>
    <h1>{e(cfg['site_name'])}<br>Quarterly Executive Briefing</h1>
    <p>Primary-source assessment of post-quantum transaction signature readiness across the top {stats['chain_count']} blockchain networks by trading volume.</p>
    <div class="cover-meta">
      <span><strong>Edition Date:</strong> {e(stats['last_updated'])}</span>
      <span><strong>Networks:</strong> {stats['chain_count']}</span>
      <span><strong>Cited Sources:</strong> {stats['source_count']} ({stats['primary_source_count']} Primary)</span>
      <span><strong>Publisher:</strong> {e(cfg['operator_name'])}</span>
    </div>
  </div>

  <h2>1. Executive Summary</h2>
  <div class="kpis">
    <div class="kpi"><div class="num">{stats['live_total_count']} / {stats['chain_count']}</div><div class="lbl">Mainnet PQ Available (1 default, 3 opt-in)</div></div>
    <div class="kpi"><div class="num">{counts['testing']}</div><div class="lbl">Actively Testing PQ Signatures</div></div>
    <div class="kpi"><div class="num">{counts['planned']}</div><div class="lbl">Formal Proposals or Roadmaps</div></div>
    <div class="kpi"><div class="num">{counts['none']}</div><div class="lbl">No Public Plan Found</div></div>
  </div>
  <div class="bar">{bar_html}</div>
  <div class="legend">{legend_html}</div>
  <ul>
    <li><strong>Default classical exposure:</strong> {stats['chain_count'] - counts['live_default']} of the top {stats['chain_count']} networks currently sign ordinary mainnet transactions with quantum-vulnerable elliptic-curve schemes by default.</li>
    <li><strong>Mainnet post-quantum adoption:</strong> Only Quantum Resistant Ledger (QRL) uses post-quantum signatures (XMSS) by default; NEAR (ML-DSA-65), Algorand (Falcon-1024), and Starknet (Falcon-512) offer opt-in post-quantum accounts on mainnet.</li>
    <li><strong>Active testing pipeline:</strong> {counts['testing']} networks (Solana, XRP Ledger, Dogecoin, TRON, Bitcoin Cash, and Tezos) have active post-quantum testing or multi-phase testnets under way.</li>
    <li><strong>Verification rigor:</strong> Every factual statement in this report cites public sources ({stats['source_count']} total references, including {stats['primary_source_count']} primary docs, BIPs/EIPs, and code repositories). {e(primary_note)}</li>
  </ul>

  <h2>2. Cross-Chain Cryptographic Algorithm Landscape</h2>
  <p>Distribution of classical and post-quantum signature families documented across all {stats['chain_count']} networks (networks using multiple schemes appear in each applicable row):</p>
  <table>
    <thead><tr><th>Signature Family</th><th>Quantum Status</th><th>Count</th><th>Networks</th></tr></thead>
    <tbody>{algo_rows}</tbody>
  </table>

  <h2 class="page-break">3. Master {stats['chain_count']}-Network Comparison Matrix</h2>
  <p style="font-size:12.5px;color:#475569">{e(vol_note)} Source counts show total sources with primary sources in parentheses (e.g., <code>4 (1p)</code>).</p>
  <table>
    <thead><tr><th>#</th><th>Network</th><th>Status</th><th>Schemes</th><th>Sources</th><th>Summary</th></tr></thead>
    <tbody>{''.join(matrix_rows)}</tbody>
  </table>

  <h2 class="page-break">4. Complete Network Research Dossiers</h2>
  {''.join(dossiers)}

  <div class="note">
    <strong>Educational Information Only — Not Advice.</strong> This briefing provides general, impersonal technical information about blockchain transaction signatures based on publicly cited sources as of {e(stats['last_updated'])}. It is not financial, investment, trading, legal, or security advice, and nothing herein is a recommendation to buy, sell, or hold any asset. {e(cfg['holdings_disclosure'])} Questions or corrections: {e(cfg['contact_email'])}.
  </div>
</div></body></html>"""
    path.write_text(doc, encoding="utf-8")


def write_license_readme(cfg, stats, path):
    text = f"""{cfg['site_name']} — Pro Report & Full Dataset ({stats['last_updated']})
====================================================================

Included files:
1. Quantum-Crypto-Readiness-Briefing-{stats['last_updated']}.html
   Open in any browser (Chrome, Edge, Safari) and press Ctrl+P / Cmd+P -> Save as PDF
   with "Background graphics" enabled for a print-ready executive PDF.

2. quantum-crypto-readiness-30-networks.csv
   UTF-8 spreadsheet ready for Excel, Google Sheets, Tableau, or Python/pandas.

3. quantum-crypto-readiness-full.json
   Complete structured JSON export covering all {stats['chain_count']} networks, {stats['source_count']} cited
   sources ({stats['primary_source_count']} primary), signature schemes, key facts, and changelogs.

License summary:
- Individual Edition: Personal / single-seat reference use. Please do not redistribute publicly.
- Team & Institutional License: Internal distribution and dashboard ingestion permitted within
  the purchasing organization. Please do not resell or republish as a competing public tracker.

Disclaimer:
Educational technical information about blockchain transaction signatures only. Not financial,
investment, trading, legal, or security advice. Research is AI-assisted with human review on
rating changes; always verify primary sources before making technical or business decisions.

Contact & corrections: {cfg['contact_email']}
Live tracker: {cfg['site_url']}
"""
    path.write_text(text, encoding="utf-8")


def main():
    cfg = load_config()
    chains = load_chains(ROOT / "data" / "chains")
    vol = load_volume_order()
    stats = compute_stats(chains)
    ordered = ordered_chains(chains, vol)
    algo_matrix = build_algorithm_matrix(ordered)

    OUT.mkdir(parents=True, exist_ok=True)
    edition = stats["last_updated"]
    report_path = OUT / f"Quantum-Crypto-Readiness-Briefing-{edition}.html"
    csv_path = OUT / "quantum-crypto-readiness-30-networks.csv"
    json_path = OUT / "quantum-crypto-readiness-full.json"
    readme_path = OUT / "README-LICENSE.txt"
    zip_path = OUT / f"quantum-crypto-readiness-pro-{edition}.zip"

    write_html_report(ordered, vol, stats, algo_matrix, cfg, report_path)
    write_csv(ordered, cfg, csv_path)
    write_full_json(ordered, vol, stats, algo_matrix, cfg, json_path)
    write_license_readme(cfg, stats, readme_path)

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in (report_path, csv_path, json_path, readme_path):
            zf.write(p, arcname=p.name)

    print(f"Built Pro Bundle into {OUT}:")
    for p in (report_path, csv_path, json_path, readme_path, zip_path):
        print(f"  - {p.name} ({p.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
