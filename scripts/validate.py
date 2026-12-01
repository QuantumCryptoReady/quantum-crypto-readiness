"""Checks every chain file against the tracker's rules before anything is published.

Usage:
  python scripts/validate.py                      # check data/chains
  python scripts/validate.py --compare BASE_DIR   # also report rating changes vs another copy of data/chains
  python scripts/validate.py --compare BASE_DIR --report report.json

Exit code 1 means a rule was broken and the change must not be published.
The report (with --report) says whether any rating changed, which decides
whether a change can publish automatically or needs a person's approval.
"""
import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHAINS_DIR = ROOT / "data" / "chains"

STATUSES = ["live_default", "live_optin", "testing", "planned", "none", "unverified"]
SOURCE_TYPES = {"primary", "secondary"}
STALE_DAYS = 30

# Words and phrases that turn facts into judgments or advice. Our own text must never use them.
# (Source titles written by other publishers are not checked.)
BANNED_PATTERNS = [
    r"\bscam\w*", r"\bfraud\w*", r"\bponzi\b", r"\brug[ -]?pull\w*", r"\bshitcoin\w*",
    r"\b(safe|good|bad|great|smart|risky|terrible) investment\b", r"\binvest(ing)? in\b",
    r"\bshould (buy|sell|hold|invest)\b", r"\bbuy\b", r"\bsell\b", r"\bprice target\b",
    r"\bto the moon\b", r"\bundervalued\b", r"\bovervalued\b", r"\bwill (go up|rise|crash|fall|moon)\b",
    r"\bguarantee\w*", r"\b100% (safe|secure)\b", r"\bunhackable\b", r"\bquantum[- ]proof\b",
    r"\bfinancial advice\b", r"\bnot worth\b", r"\bavoid this\b", r"\bdead (coin|chain|project)\b",
]
BANNED_RE = [re.compile(p, re.IGNORECASE) for p in BANNED_PATTERNS]
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def load_chains(directory):
    chains = {}
    for path in sorted(Path(directory).glob("*.json")):
        with open(path, encoding="utf-8") as f:
            chains[path.stem] = json.load(f)
    return chains


def is_date(value):
    if not isinstance(value, str) or not DATE_RE.match(value):
        return False
    try:
        dt.date.fromisoformat(value)
        return True
    except ValueError:
        return False


def check_language(text, where, errors):
    for rx in BANNED_RE:
        m = rx.search(text or "")
        if m:
            errors.append(f"{where}: uses banned wording '{m.group(0)}'. State facts only, no judgments or advice.")


def check_chain(cid, c, errors, warnings, today):
    w = f"[{cid}]"
    for key in ["id", "name", "symbol", "status", "status_summary", "signature_schemes", "facts", "sources", "last_checked", "changelog"]:
        if key not in c:
            errors.append(f"{w} missing field '{key}'")
    if errors and any(e.startswith(w + " missing") for e in errors):
        return
    if c["id"] != cid:
        errors.append(f"{w} id '{c['id']}' must match the file name")
    status = c["status"]
    if status not in STATUSES:
        errors.append(f"{w} status '{status}' is not one of {STATUSES}")
        return

    check_language(c["status_summary"], f"{w} status_summary", errors)

    # Sources
    src_by_id = {}
    for s in c["sources"]:
        sid = s.get("id")
        if not sid or sid in src_by_id:
            errors.append(f"{w} source ids must be present and unique (problem with '{sid}')")
            continue
        src_by_id[sid] = s
        if not str(s.get("url", "")).startswith("https://"):
            errors.append(f"{w} source {sid} needs an https:// URL")
        if s.get("type") not in SOURCE_TYPES:
            errors.append(f"{w} source {sid} type must be 'primary' or 'secondary'")
        if not s.get("title") or not s.get("publisher"):
            errors.append(f"{w} source {sid} needs a title and publisher")
        if not is_date(s.get("accessed")):
            errors.append(f"{w} source {sid} needs an 'accessed' date (YYYY-MM-DD)")

    cited = set()

    def check_refs(refs, where):
        if not refs:
            errors.append(f"{where} has no sources. No source, no claim.")
        for r in refs or []:
            if r not in src_by_id:
                errors.append(f"{where} cites unknown source '{r}'")
            cited.add(r)

    for i, fact in enumerate(c["facts"]):
        where = f"{w} fact {i + 1}"
        if not fact.get("text"):
            errors.append(f"{where} is empty")
        check_language(fact.get("text"), where, errors)
        check_refs(fact.get("sources"), where)

    for i, sch in enumerate(c["signature_schemes"]):
        where = f"{w} signature scheme {i + 1}"
        if not sch.get("name") or not isinstance(sch.get("quantum_vulnerable"), bool):
            errors.append(f"{where} needs a name and quantum_vulnerable true/false")
        check_language(sch.get("name"), where, errors)
        check_refs(sch.get("sources"), where)

    for sid in src_by_id:
        if sid not in cited:
            warnings.append(f"{w} source {sid} is listed but never cited")

    primaries = sum(1 for sid in cited if src_by_id.get(sid, {}).get("type") == "primary")
    secondaries = sum(1 for sid in cited if src_by_id.get(sid, {}).get("type") == "secondary")
    total = primaries + secondaries

    # Evidence rules (see content/methodology.html)
    if status in ("live_default", "live_optin"):
        if total < 2 or primaries < 1:
            errors.append(f"{w} '{status}' needs at least 2 cited sources including 1 primary (has {total}, {primaries} primary)")
    elif status == "testing":
        if total < 2 or primaries < 1:
            errors.append(f"{w} 'testing' needs at least 2 cited sources including 1 primary (has {total}, {primaries} primary)")
    elif status == "planned":
        if total < 1:
            errors.append(f"{w} 'planned' needs at least 1 cited source")
    elif status == "none":
        if total < 1 or not c["signature_schemes"]:
            errors.append(f"{w} 'none' needs a cited source documenting the current signature scheme")

    if status in ("planned", "none") and primaries == 0:
        warnings.append(f"{w} has no primary source yet; find official documentation on the next check")

    if status == "unverified":
        if c["facts"] or c["signature_schemes"]:
            warnings.append(f"{w} is 'unverified' but has facts; set a real status once evidence meets the rules")
    else:
        if not c["facts"]:
            errors.append(f"{w} a rated chain needs at least one fact")
        if not is_date(c["last_checked"]):
            errors.append(f"{w} needs last_checked (YYYY-MM-DD)")
        else:
            checked = dt.date.fromisoformat(c["last_checked"])
            if checked > today:
                errors.append(f"{w} last_checked is in the future")
            elif (today - checked).days > STALE_DAYS:
                warnings.append(f"{w} last checked {c['last_checked']}, more than {STALE_DAYS} days ago")

    for i, entry in enumerate(c["changelog"]):
        if not is_date(entry.get("date")) or not entry.get("change"):
            errors.append(f"{w} changelog entry {i + 1} needs a date and a description")
        check_language(entry.get("change"), f"{w} changelog entry {i + 1}", errors)


NEWS_CATEGORIES = {"reality_check", "protocol", "standards"}


def check_news(path, chain_ids, errors, warnings, today):
    """News and reality checks follow the same evidence and wording rules as chain data."""
    if not Path(path).exists():
        return 0
    with open(path, encoding="utf-8") as f:
        items = json.load(f)
    seen = set()
    for i, item in enumerate(items):
        nid = item.get("id") or f"#{i + 1}"
        w = f"[news {nid}]"
        if not item.get("id") or nid in seen:
            errors.append(f"{w} needs a unique id")
        seen.add(nid)
        for key in ("title", "date", "category", "reality", "takeaway", "sources"):
            if not item.get(key):
                errors.append(f"{w} missing field '{key}'")
        if item.get("category") not in NEWS_CATEGORIES:
            errors.append(f"{w} category must be one of {sorted(NEWS_CATEGORIES)}")
        if item.get("category") == "reality_check" and not item.get("claim"):
            errors.append(f"{w} a reality check needs the 'claim' it is checking")
        if not is_date(item.get("date")):
            errors.append(f"{w} needs a date (YYYY-MM-DD)")
        elif dt.date.fromisoformat(item["date"]) > today:
            errors.append(f"{w} date is in the future")
        for cid in item.get("chains", []):
            if cid not in chain_ids:
                errors.append(f"{w} refers to unknown chain '{cid}'")
        # 'claim' quotes what others said, so only our own wording is checked.
        for key in ("title", "reality", "takeaway"):
            check_language(item.get(key), f"{w} {key}", errors)
        primaries = 0
        for j, s in enumerate(item.get("sources") or []):
            where = f"{w} source {j + 1}"
            if not str(s.get("url", "")).startswith("https://"):
                errors.append(f"{where} needs an https:// URL")
            if s.get("type") not in SOURCE_TYPES:
                errors.append(f"{where} type must be 'primary' or 'secondary'")
            if not s.get("title") or not s.get("publisher"):
                errors.append(f"{where} needs a title and publisher")
            primaries += s.get("type") == "primary"
        if item.get("sources") and primaries == 0:
            errors.append(f"{w} needs at least 1 primary source")
    return len(items)


def compare(base_dir, chains):
    base = load_chains(base_dir) if Path(base_dir).exists() else {}
    rating_changes = []
    for cid, c in chains.items():
        old = base.get(cid)
        if old is None:
            rating_changes.append({"chain": cid, "from": None, "to": c.get("status"), "kind": "added"})
        elif old.get("status") != c.get("status"):
            rating_changes.append({"chain": cid, "from": old.get("status"), "to": c.get("status"), "kind": "changed"})
    for cid in base:
        if cid not in chains:
            rating_changes.append({"chain": cid, "from": base[cid].get("status"), "to": None, "kind": "removed"})
    # Wording changes: new or edited facts, summaries or signature schemes (not just dates and links).
    text_changes = []
    for cid, c in chains.items():
        old = base.get(cid)
        if old is None:
            continue
        for key in ("status_summary", "facts", "signature_schemes"):
            if old.get(key) != c.get(key):
                text_changes.append({"chain": cid, "field": key})
    return rating_changes, text_changes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=str(CHAINS_DIR))
    ap.add_argument("--news", default=str(ROOT / "data" / "news.json"))
    ap.add_argument("--compare", help="another copy of data/chains to compare ratings against")
    ap.add_argument("--report", help="write a JSON report here")
    ap.add_argument("--today", help="override today's date (YYYY-MM-DD), for testing")
    args = ap.parse_args()

    today = (
        dt.date.fromisoformat(args.today)
        if args.today
        else max(dt.date.today(), dt.datetime.now(dt.timezone.utc).date())
    )
    chains = load_chains(args.dir)
    errors, warnings = [], []
    if not chains:
        errors.append("no chain files found")
    for cid, c in chains.items():
        check_chain(cid, c, errors, warnings, today)
    news_count = check_news(args.news, set(chains), errors, warnings, today)

    rating_changes, text_changes = [], []
    if args.compare:
        rating_changes, text_changes = compare(args.compare, chains)
        for rc in rating_changes:
            if rc["kind"] == "changed":
                c = chains[rc["chain"]]
                latest = c["changelog"][-1] if c.get("changelog") else None
                if not latest or latest.get("date") != c.get("last_checked"):
                    errors.append(f"[{rc['chain']}] rating changed, so add a changelog entry dated {c.get('last_checked')} explaining why")

    for wmsg in warnings:
        print("WARNING " + wmsg)
    for e in errors:
        print("ERROR   " + e)
    if args.compare:
        if rating_changes:
            for rc in rating_changes:
                print(f"RATING  {rc['chain']}: {rc['from']} -> {rc['to']} ({rc['kind']})")
        else:
            print("RATING  no rating changes")
        for tc in text_changes:
            print(f"WORDING {tc['chain']}: {tc['field']} changed")
    print(f"Checked {len(chains)} chains and {news_count} news items: {len(errors)} errors, {len(warnings)} warnings.")

    if args.report:
        with open(args.report, "w", encoding="utf-8") as f:
            json.dump({"ok": not errors, "errors": errors, "warnings": warnings,
                       "rating_changes": rating_changes, "text_changes": text_changes,
                       "needs_approval": bool(rating_changes)}, f, indent=2)
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
