"""Match tenders to businesses, exactly as the build pack's Matching section says.

1. Hard filters: region, closes in under 3 business days, above max size, the
   business's own skip words, tender not open.
2. Score out of 100: trade code 40, trade keyword in title 30, in description 15,
   buyer the business asked for help with before 15.
3. Keep 50 and up, at most 10 per business, highest score first, closing soonest
   breaks ties.
"""
import re
import unicodedata
from datetime import date, datetime, timedelta
from functools import lru_cache
from pathlib import Path

import yaml

from . import db

HERE = Path(__file__).parent
SEND_LINE = 50
MAX_PER_EMAIL = 10
MIN_BUSINESS_DAYS = 3
CLOSING_SOON_DAYS = 5

W_CODE, W_TITLE, W_DESC, W_BUYER = 40, 30, 15, 15


@lru_cache(maxsize=1)
def load_trades(path=None):
    items = yaml.safe_load(Path(path or HERE / "trades.yaml").read_text(encoding="utf-8"))
    return {t["id"]: t for t in items}


def business_days_between(start, end):
    """Weekdays from start (exclusive) to end (inclusive)."""
    if end <= start:
        return 0
    days, d = 0, start
    while d < end:
        d += timedelta(days=1)
        if d.weekday() < 5:
            days += 1
    return days


def _pattern(words):
    words = [w for w in words if w]
    if not words:
        return None
    alts = "|".join(re.escape(w) for w in sorted(words, key=len, reverse=True))
    return re.compile(rf"(?<![\w-])({alts})(?![\w-])", re.IGNORECASE)


@lru_cache(maxsize=256)
def _compiled(words):
    return _pattern(list(words))


def find(words, text):
    pat = _compiled(tuple(words))
    if not pat or not text:
        return []
    return sorted({m.group(1).lower() for m in pat.finditer(text)})


def strip_words(words, text):
    pat = _compiled(tuple(words))
    return pat.sub(" ", text) if (pat and text) else (text or "")


# Toronto and Quebec publish a title and a broad category, not a full description, so the usual
# "title plus description plus code" sum can't work. Their own word lists (open_data in trades.yaml) decide.
TITLE_SOURCES = {"toronto_bids", "seao"}
DESK_TRADES = {"engineering_consulting", "av_it", "printing"}                   # can win professional services
SUPPLY_TRADES = {"furniture", "signage", "printing", "av_it", "security_systems"}  # can win goods-only contracts
W_OPEN_TITLE, W_OPEN_CODE = 55, 25


def plain(text):
    """Lower case, no accents, straight apostrophes: how the open_data words are written."""
    text = unicodedata.normalize("NFD", (text or "").replace("\u2019", "'"))
    return "".join(c for c in text if not unicodedata.combining(c)).lower()


def score_title_source(tender, trade):
    rules = trade.get("open_data") or {}
    title, group = plain(tender["title"]), plain(tender.get("unspsc_text"))
    if find(rules.get("skip") or [], title):
        return 0, []
    desk = "services professionnels" in group + " " + title or re.search(r"\b(consult\w*|professional \w+ ?\w* ?services|professional services)\b", title)
    if desk and trade["id"] not in DESK_TRADES or trade["id"] == "engineering_consulting" and not desk:
        return 0, []
    if tender.get("category") == "goods" and trade["id"] not in SUPPLY_TRADES:
        return 0, []
    points, reasons = 0, []
    hit = find(rules.get("words") or [], title)
    code = [c for c in tender.get("unspsc_codes") or [] if any(c.startswith(p) for p in rules.get("codes") or [])]
    if hit:
        points, reasons = W_OPEN_TITLE, ["title: " + ", ".join(hit[:3])]
    if code:
        points += W_OPEN_CODE if hit else SEND_LINE
        reasons.append("code " + code[0])
    return points, reasons


def score_for_trade(tender, trade):
    """Return (points, reasons) for one tender against one trade, before the buyer bonus."""
    if tender.get("source_id") in TITLE_SOURCES:
        return score_title_source(tender, trade)
    title = strip_words(trade.get("skip", []), tender["title"])
    desc = strip_words(trade.get("skip", []), tender.get("description") or "")
    code_text = strip_words(trade.get("skip", []), tender.get("unspsc_text") or "")
    codes = tender.get("unspsc_codes") or []
    points, reasons = 0, []
    prefixes = trade.get("code_prefixes") or []
    code_hit = [c for c in codes if any(c.startswith(p) for p in prefixes)]
    code_word_hit = find(trade["keywords"], code_text)
    if code_hit or code_word_hit:
        points += W_CODE
        reasons.append("code " + (code_hit[0] if code_hit else "description: " + code_word_hit[0]))
    t_hit = find(trade["keywords"], title)
    if t_hit:
        points += W_TITLE
        reasons.append("title: " + ", ".join(t_hit[:3]))
    d_hit = find(trade["keywords"], desc)
    if d_hit:
        points += W_DESC
        reasons.append("description: " + ", ".join(d_hit[:3]))
    return points, reasons


def hard_filter(tender, prefs, today):
    """Return a reason to drop the tender, or None to keep it."""
    if tender.get("status", "open") != "open":
        return "not open"
    regions = tender.get("regions") or []
    wanted = prefs.get("provinces") or []
    if wanted and regions and "CA" not in regions and not set(regions) & set(wanted):
        return "outside regions"
    closes = tender.get("closes_at")
    if closes:
        close_day = datetime.fromisoformat(closes).date()
        if business_days_between(today, close_day) < MIN_BUSINESS_DAYS:
            return "closes too soon"
    cap = prefs.get("max_contract_value_cents")
    value = tender.get("estimated_value_cents")
    if cap and value and value > cap:
        return "too big"
    skips = (prefs.get("skip_keywords") or []) + (prefs.get("learned_skip_keywords") or [])
    hit = find(skips, " ".join([tender["title"], tender.get("description") or ""]))
    if hit:
        return "skip word: " + hit[0]
    return None


def score(tender, prefs, today, helped_buyers=()):
    """Return (score, reasons) or (0, [why dropped])."""
    why = hard_filter(tender, prefs, today)
    if why:
        return 0, [why]
    trades = load_trades()
    best, best_reasons = 0, []
    for tid in prefs.get("trades") or []:
        trade = trades.get(tid)
        if not trade:
            continue
        pts, reasons = score_for_trade(tender, trade)
        include = find(prefs.get("include_keywords") or [], tender["title"] + " " + (tender.get("description") or ""))
        if include and pts < W_TITLE + W_DESC:
            pts += W_DESC
            reasons.append("your keyword: " + include[0])
        if pts > best:
            best, best_reasons = pts, [trade["name"]["en"] + ": " + "; ".join(reasons)]
    if best and tender["buyer"] in helped_buyers:
        best += W_BUYER
        best_reasons.append("buyer you asked about before")
    return min(best, 100), best_reasons


def section_for(tender, today, already_matched):
    if already_matched:
        return "updated"
    closes = tender.get("closes_at")
    if closes and business_days_between(today, datetime.fromisoformat(closes).date()) <= CLOSING_SOON_DAYS:
        return "closing_soon"
    return "new"


def tender_from_row(row):
    t = dict(row)
    t["regions"] = db.unj(row["regions"])
    t["unspsc_codes"] = db.unj(row["unspsc_codes"])
    return t


def prefs_for(con, business_id):
    row = con.execute("select * from preferences where business_id=?", (business_id,)).fetchone()
    if not row:
        return {}
    p = dict(row)
    for k in ("trades", "provinces", "include_keywords", "skip_keywords", "learned_skip_keywords"):
        p[k] = db.unj(p[k])
    return p


# A source that gets switched off stops showing up at once, even with its tenders still stored.
OPEN_TENDERS = ("select * from tenders where status='open' "
                "and source_id not in (select id from sources where status<>'on')")


def run_for_business(con, business_id, today=None, save=True):
    """Match open tenders that are new or changed since this business last saw them."""
    today = today or date.today()
    prefs = prefs_for(con, business_id)
    helped = {r[0] for r in con.execute(
        """select t.buyer from matches m join tenders t on t.id=m.tender_id
           where m.business_id=? and m.response='wants_help'""", (business_id,))}
    seen = {r["tender_id"]: r["created_at"] for r in con.execute(
        "select tender_id, created_at from matches where business_id=?", (business_id,))}
    picked = []
    for row in con.execute(OPEN_TENDERS):
        t = tender_from_row(row)
        matched_at = seen.get(t["id"])
        if matched_at and t["last_changed_at"] <= matched_at:
            continue  # already sent and nothing changed
        pts, reasons = score(t, prefs, today, helped)
        if pts >= SEND_LINE:
            picked.append((pts, t.get("closes_at") or "9999", t, reasons, bool(matched_at)))
    picked.sort(key=lambda x: (-x[0], x[1]))
    out = []
    for pts, _, t, reasons, again in picked[:MAX_PER_EMAIL]:
        sec = section_for(t, today, again)
        out.append({"tender": t, "score": pts, "reasons": reasons, "section": sec})
        if save:
            con.execute(
                """insert into matches (id, business_id, tender_id, score, reasons, section, action_token, created_at)
                   values (?,?,?,?,?,?,?,?)
                   on conflict(business_id, tender_id) do update set score=excluded.score,
                     reasons=excluded.reasons, section=excluded.section, created_at=excluded.created_at,
                     send_id=null""",
                (db.new_id(), business_id, t["id"], pts, db.j(reasons), sec, db.new_id(), db.now()),
            )
    if save:
        con.commit()
    return out, max(0, len(picked) - MAX_PER_EMAIL)


def open_counts(con, today):
    """Open tenders per trade that a new signup could still bid on: the numbers the website shows.
    Returns {"total": n, "trades": {code: {"all": n, "on": n}}} where "on" counts Ontario or Canada-wide."""
    trades = load_trades()
    out, seen = {}, set()
    for row in con.execute(OPEN_TENDERS):
        t = tender_from_row(row)
        if hard_filter(t, {}, today):
            continue
        regions = t.get("regions") or []
        for code, trade in trades.items():
            if score_for_trade(t, trade)[0] >= SEND_LINE:
                c = out.setdefault(code, {"all": 0, "on": 0})
                c["all"] += 1
                if not regions or "ON" in regions or "CA" in regions:
                    c["on"] += 1
                seen.add(t["id"] if "id" in t else row["id"])
    return {"total": len(seen), "trades": out, "as_of": today.isoformat()}
