"""Read CanadaBuys award notices (Open Government Licence - Canada) into the results table.

Confirmed column names (CanadaBuys supporting documentation):
  contractAwardDate-dateAttributionContrat, contractAmount-montantContrat,
  contractCurrency-contratMonnaie, awardStatus-attributionStatut-eng,
  referenceNumber-numeroReference, solicitationNumber-numeroSollicitation.
The winner and bidder-count columns could not be confirmed from here, so they
are found by name. Run `python -m collector award-columns` on the first real
file: it prints every header and which one each field was read from. A field
with no matching column stays empty. Values are never guessed.
"""
import re
from datetime import date

from . import canadabuys, db, matcher, prices

# field -> exact names first, then a name pattern to look for
FIELDS = {
    "ref": (["referenceNumber-numeroReference"], r"^referenceNumber"),
    "solicitation": (["solicitationNumber-numeroSollicitation"], r"^solicitationNumber"),
    "title": (["title-titre-eng"], r"^title.*-eng$"),
    "title_fr": (["title-titre-fra"], r"^title.*-fra$"),
    "buyer": (["contractingEntityName-nomEntitContractante-eng"], r"^contractingEntityName.*-eng$"),
    "buyer_city": (["contractingEntityAddressCity-entiteContractanteAdresseVille-eng"], r"^contractingEntityAddressCity.*-eng$"),
    "buyer_province": (["contractingEntityAddressProvince-entiteContractanteAdresseProvince-eng"], r"^contractingEntityAddressProvince.*-eng$"),
    "regions_del": (["regionsOfDelivery-regionsLivraison-eng"], r"^regionsOfDelivery.*-eng$"),
    "unspsc": (["unspsc"], r"^unspsc$"),
    "unspsc_desc": (["unspscDescription-eng"], r"^unspscDescription.*-eng$"),
    "category": (["procurementCategory-categorieApprovisionnement"], r"^procurementCategory"),
    "url": (["noticeURL-URLavis-eng"], r"^noticeURL.*-eng$"),
    "award_date": (["contractAwardDate-dateAttributionContrat"], r"(contract)?AwardDate"),
    "amount": (["contractAmount-montantContrat"], r"^(contractAmount|totalContractValue|contractValue)"),
    "currency": (["contractCurrency-contratMonnaie"], r"^contractCurrency"),
    "status": (["awardStatus-attributionStatut-eng"], r"^awardStatus.*-eng$"),
    "winner": ([], r"^supplier(Legal)?Name.*-eng$|^supplierLegalName|^supplierName|^supplierOperatingName.*-eng$"),
    "bidders": ([], r"numberOfBids|bidsReceived|numberOfTenders|nombreSoumissions"),
}


def detect_columns(headers):
    found = {}
    for field, (exact, pattern) in FIELDS.items():
        hit = next((h for h in exact if h in headers), None)
        if not hit and pattern:
            hit = next((h for h in headers if re.search(pattern, h, re.I)), None)
        found[field] = hit
    return found


def _money_cents(value):
    value = (value or "").strip()
    if not value:
        return None
    clean = re.sub(r"[^\d.\-]", "", value.replace(",", ""))
    try:
        cents = round(float(clean) * 100)
    except ValueError:
        return None
    return cents if cents > 0 else None


def _int(value):
    value = (value or "").strip()
    try:
        n = int(float(value))
    except ValueError:
        return None
    return n if n > 0 else None


def best_trade(item, trades=None):
    """Trade with the most points for this award, if it clearly fits one (code or title hit)."""
    trades = trades or matcher.load_trades()
    best, best_pts = None, 0
    for code, trade in trades.items():
        pts, _ = matcher.score_for_trade(item, trade)
        if pts > best_pts:
            best, best_pts = code, pts
    return best if best_pts >= matcher.W_TITLE else None


def to_result(row, cols, trades=None):
    g = lambda f: (row.get(cols[f]) or "").strip() if cols.get(f) else ""
    ref = g("ref") or g("solicitation")
    title = g("title") or g("title_fr")
    if not ref or not title:
        return None
    if g("status") and g("status").lower() == "cancelled":
        return None
    currency = g("currency").upper()
    winners = canadabuys.split_list(g("winner"))
    amounts = canadabuys.split_list(g("amount")) if cols.get("amount") else []
    price = None
    # one supplier and one amount in Canadian dollars, or the price stays empty
    if len(amounts) == 1 and len(winners) <= 1 and currency in ("", "CAD"):
        price = _money_cents(amounts[0])
    codes = [c for c in (re.sub(r"\D", "", x) for x in canadabuys.split_list(g("unspsc"))) if len(c) == 8]
    provinces = canadabuys.regions_to_provinces(g("regions_del")) or canadabuys.regions_to_provinces(g("buyer_province"))
    r = {
        "source_id": "canadabuys_awards",
        "source_ref": ref,
        "solicitation": g("solicitation") or None,
        "buyer": g("buyer") or "Government of Canada",
        "title": title,
        "province": provinces[0] if len(provinces) == 1 else None,
        "city": g("buyer_city") or None,
        "unspsc_codes": codes,
        "unspsc_text": " | ".join(canadabuys.split_list(g("unspsc_desc"))),
        "awarded_at": canadabuys.parse_date(g("award_date")),
        "winner": winners[0] if len(winners) == 1 else None,
        "winning_price_cents": price,
        "bidder_count": _int(g("bidders")),
        "source_url": g("url") or "https://canadabuys.canada.ca/",
    }
    r["trade"] = best_trade(r, trades)
    return r


def parse(text):
    rows = canadabuys.read_rows(text)
    if not rows:
        return [], {}
    cols = detect_columns(list(rows[0].keys()))
    trades = matcher.load_trades()
    out = {}
    for row in rows:
        r = to_result(row, cols, trades)
        if r:
            out[r["source_ref"]] = r  # later rows (amendments) replace earlier ones
    return list(out.values()), cols


def upsert_result(con, r):
    row = con.execute("select id from results where source_id=? and source_ref=?",
                      (r["source_id"], r["source_ref"])).fetchone()
    cols = ["buyer", "title", "province", "city", "unspsc_codes", "trade", "awarded_at", "winner",
            "winning_price_cents", "bidder_count", "source_url"]
    vals = [db.j(r[c]) if c == "unspsc_codes" else r.get(c) for c in cols]
    if row is None:
        con.execute(f"insert into results (id, source_id, source_ref, {', '.join(cols)}, first_seen_at) "
                    f"values (?,?,?,{','.join('?' * len(cols))},?)",
                    [db.new_id(), r["source_id"], r["source_ref"], *vals, db.now()])
        return "new"
    con.execute(f"update results set {', '.join(c + '=?' for c in cols)} where id=?", [*vals, row["id"]])
    return "updated"


# ---------- past results lookup ----------

MIN_RESULTS = 3
MAX_RESULTS = 20
YEARS_BACK = 5
STOP = set("""the and for with from into this that your des les pour avec dans une sur aux est
supply delivery services service contract project projects work works various canada federal
building buildings site sites replacement repair repairs installation upgrade upgrades system systems""".split())


def _words(text):
    return {w for w in re.findall(r"[a-zà-ÿ]{4,}", (text or "").lower()) if w not in STOP}


def _nice(cents, up):
    """Round a dollar amount (in cents) to a clean scale end, returned in $k."""
    k = cents / 100000
    step = 10 if k < 200 else 50 if k < 1000 else 250
    if k < 50:
        step = 5
    import math
    v = (math.ceil(k / step) if up else math.floor(k / step)) * step
    return max(v, 0)


def _round_k(cents):
    k = cents / 100000
    if k >= 1000:
        return round(k / 10) * 10
    if k >= 100:
        return round(k / 5) * 5
    return round(k)


def _pct(sorted_vals, p):
    i = (len(sorted_vals) - 1) * p
    lo = int(i)
    hi = min(lo + 1, len(sorted_vals) - 1)
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (i - lo)


def lookup(con, tender, trade, provinces=(), today=None):
    """Similar past federal awards for a tender, or None when there are too few to be useful.

    Uses the website's strict filter (prices.py), so a thermostat swap or a standing offer never sets
    the range. Always across Canada: the notices often carry the buyer's head office as the province."""
    if not trade:
        return None
    today = today or date.today()
    since = date(today.year - YEARS_BACK, today.month, 1).isoformat()
    rows = [dict(r) for r in con.execute(
        "select * from results where winning_price_cents >= ? and awarded_at between ? and ?",
        (prices.MIN_CENTS, since, today.isoformat())) if prices.fits_row(r["title"], r["unspsc_codes"], trade)]
    want = _words(tender.get("title"))
    if not want:
        return None
    for r in rows:
        r["overlap"] = len(want & _words(r["title"]))
    pick = list({(prices.clean_title(r["title"]).lower(), r["winning_price_cents"]): r
                 for r in rows if r["overlap"] >= 1}.values())
    if len(pick) < MIN_RESULTS:
        return None
    pick.sort(key=lambda r: (r["overlap"], r["awarded_at"] or ""), reverse=True)
    pick = pick[:MAX_RESULTS]
    amounts = sorted(r["winning_price_cents"] for r in pick)
    lo_c, hi_c = (_pct(amounts, 0.2), _pct(amounts, 0.8)) if len(amounts) >= 5 else (amounts[0], amounts[-1])
    years = sorted({r["awarded_at"][:4] for r in pick if r["awarded_at"]})
    bidders = sorted(r["bidder_count"] for r in pick if r["bidder_count"])
    winners = [r["winner"] for r in pick if r["winner"]]
    won = None
    if winners:
        top = max(set(winners), key=winners.count)
        c = winners.count(top)
        won = ("same", c, len(winners)) if c >= 2 else ("different", len(set(winners)), len(winners))
    return {
        "n": len(pick),
        "years": (f"{years[0]} to {years[-1]}" if len(years) > 1 else (years[0] if years else "")),
        "bidders": (f"{bidders[0]} to {bidders[-1]}" if bidders and bidders[0] != bidders[-1]
                    else (str(bidders[0]) if bidders else None)),
        "lo": _round_k(lo_c), "hi": _round_k(hi_c),
        "min": _nice(amounts[0], up=False), "max": _nice(amounts[-1], up=True),
        "won_kind": won,
        "where": "CA",
        "sources": [r["source_url"] for r in pick],
    }
