"""Past contract prices for the public website (web/src/data/prices.json).

The email matcher casts a wide net on purpose. A public page can't: one wrong contract makes the
whole list look unreliable. So a contract is shown here only when its own title names the work,
it isn't a goods purchase or a standing arrangement, and it has one published price.

No province: the notices often carry the buyer's head office (a Fort Smith, NT job filed under
Quebec), so a province breakdown would be wrong.
"""
import json
import re
from datetime import date
from functools import lru_cache

MIN_CENTS = 5000 * 100
YEARS_BACK = 5
MIN_JOBS = 15  # fewer than this and the trade isn't shown

# trade -> words the title must contain (English or French)
TITLE = {
    "roofing": r"\broof(s|ing)?\b|toiture|couverture de toit",
    "electrical": r"\belectrical\b|\blighting (upgrade|replacement|retrofit)|switchgear|\bswitch replacement|generator (replacement|upgrade|installation)|fire alarm (system )?(replacement|upgrade|panel)|transformer replacement|électrique",
    "plumbing_hvac": r"\bhvac\b|plumbing|\bboilers?\b|chiller|air handling|\bheating (system|plant|upgrade)|ventilation (system|upgrade)|plomberie|chaudière",
    "painting": r"\b(re)?painting\b|peinture",
    "landscaping": r"landscap|grass cutting|mowing|lawn (maintenance|care)|grounds? ?-?(maintenance|keeping|care)|horticultur|tree (removal|trimming|pruning)|aménagement paysager|gazon",
    "snow_removal": r"snow (removal|clearing|and ice|plow(ing)?\b)|snow clear|déneigement",
    "paving_concrete": r"\b(re)?paving\b|\basphalt\b|\bconcrete\b|parking lot|sidewalk|pavage|béton",
    "demolition_abatement": r"\bdemolition\b|\babatement\b|asbestos|démolition|désamiantage",
    "janitorial": r"janitorial|\bcleaning\b|housekeeping|custodial|entretien ménager|conciergerie|nettoyage",
    "general_contracting": r"renovation|\b(re)?construction\b|\bfit-?up\b|refurbish|rehabilitation|\bwharf\b|(building|washroom|kitchen|office|floor|bridge|dock|canal|foundation|window|door|elevator|station|facility|envelope|structural|interior|exterior)s?\b.*\b(repairs?|upgrades?|replacement|retrofit|modernization)|rénovation|réfection|réaménagement",
    "furniture": r"furniture|\bchairs?\b|\bdesks?\b|workstations?|mobilier|cabinets?\b|lockers?\b",
    "engineering_consulting": r"\bengineering (services|consult|design|stud)|architectural|\bdesign services|consulting services|geotechnical|feasibility|environmental (assessment|consult|site)|services[- ]conseils?|génie",
}
# Trades too small for their own page on the site; used for the past prices in the emails.
EMAIL_TITLE = {
    "doors_windows": r"\b(doors?|windows?)\b.*\b(replacement|repairs?|installation|upgrades?)|\b(replacement|repairs?|installation) of .*\b(doors?|windows?)\b|\bportes\b|fenêtres",
    "flooring": r"\bflooring\b|\bcarpet(ing)? (replacement|installation)|floor (covering|replacement)|revêtements? de sol",
    "fencing": r"\bfenc(e|es|ing)\b|clôture",
    "security_systems": r"security systems?|access control|\bcctv\b|intrusion (detection|alarm)|video surveillance|système de sécurité",
    "signage": r"\bsignage\b|\bsigns\b|wayfinding|signalisation",
    "moving_storage": r"\bmoving (services|and)|relocation services|déménagement",
    "printing": r"\bprinting\b|impression de",
}
# construction and service trades must also carry a matching goods-and-services code
CODE = {
    "roofing": ("72", "3015"), "electrical": ("72",), "plumbing_hvac": ("72",), "painting": ("72",),
    "paving_concrete": ("72",), "demolition_abatement": ("72", "76"), "general_contracting": ("72",),
    "landscaping": ("70", "72"), "snow_removal": ("72", "76"), "janitorial": ("76",),
    "furniture": ("56",), "engineering_consulting": ("80", "81", "77"),
}
SKIP = {
    "*": r"standing offer|supply arrangement|source list|\bRFSA\b|\bRFSO\b|\bRISO\b|\bSOSA\b|\bSOA\b|offre [àa] commandes|arrangement en mati|translation|traduction"
         r"|^\s*(amend|amd)|\bvessel\b|\bCCGS\b|\bHMCS\b|\bship\b|aircraft|vehicle|software|licen[cs]e|munition|ordnance|\btraining\b|\bguards?\b",
    "roofing": r"shelter|design|snow", "painting": r"spray paint|face paint|traffic paint|body ?work|\bsupply of\b",
    "landscaping": r"mower|tractor|\bkit\b|equipment", "snow_removal": r"acquisition|snowplow for|equipment|blower",
    "paving_concrete": r"machine|materials?\b|equipment", "demolition_abatement": r"materials?\b|explosive|design",
    "janitorial": r"products?\b|supplies|equipment|ductwork|machine|uniform|laundry|manhole|clean ?up",
    "general_contracting": r"materials?\b|consult|engineering|\bdesign\b|architect|janitorial|snow|\btools?\b|survey|inspection",
    "electrical": r"\bhardware\b|supplies|design|consult", "plumbing_hvac": r"\bfuel\b|propane|design|consult|rental|generator|\bdams?\b|barrage",
}
NO_CODE_OK = {"roofing", "general_contracting", "paving_concrete", "demolition_abatement", "landscaping", "snow_removal",
              "plumbing_hvac", "janitorial"}
GOODS = re.compile(r"tractor|trailer|\bsupply of\b|supplies\b|products?\b|manufactur|cabinet|\bsystem$|purchase|acquisition", re.I)
_T = {k: re.compile(v, re.I) for k, v in TITLE.items()}
_ALL = {**_T, **{k: re.compile(v, re.I) for k, v in EMAIL_TITLE.items()}}
_S = {k: re.compile(v, re.I) for k, v in SKIP.items()}
COMPANY = re.compile(r"\b(ltd|limited|limit[ée]e|lt[ée]e|inc|corp|corporation|llp|lp|ulc|s\.?e\.?n\.?c|enr|company|group|groupe|"
                     r"construction|contracting|services|enterprises|entreprises|roofing|electric|mechanical)\b", re.I)
REF = re.compile(r"^(?:(?:amend(?:ment)?\s*\d+|contract workspace|contract|ITQ|RFP|IFB|LEL)\s*[-–_:]*\s*)+", re.I)
NUM = re.compile(r"^[\s\-–_:]*(?=[A-Z0-9.\-/_ ]{0,24}\d{3})[A-Z0-9]{2,}(?:[\-_./ ][A-Z0-9]*\d[A-Z0-9]*)*\s*[-–—_:,]+\s*")


def clean_title(title):
    """Drop file numbers and prefixes such as 'EV385-261739 - Contract - '."""
    t = re.sub(r"[\x00-\x1f\s]+", " ", title or "").strip()
    for _ in range(4):
        n = NUM.sub("", REF.sub("", t, count=1), count=1).strip(" -–—_:,")
        if n == t or len(n) < 8:
            break
        t = n
    t = re.sub(r"^\d{5,}[A-Z0-9]*[\s\-–]+(?=\S.{7})", "", t)
    t = re.sub(r"[\s_\-–]*(\bCW|_NCR|\bSS)$", "", t).replace("_", " ").strip()
    return t[:1].upper() + t[1:]


def fits(title, codes, trade):
    """True when this past contract is clearly work in this trade."""
    if trade not in _ALL or not _ALL[trade].search(title) or _S["*"].search(title):
        return False
    if trade in _S and _S[trade].search(title):
        return False
    if not codes:  # older notices often have none: trust the title for hands-on trades, never for goods
        return trade in NO_CODE_OK and not GOODS.search(title)
    return trade not in CODE or any(str(c).startswith(CODE[trade]) for c in codes)


@lru_cache(maxsize=None)
def fits_row(title, codes_json, trade):
    """fits() for a database row. Remembered, because every tender in a run looks through the same contracts."""
    return fits(title, json.loads(codes_json or "[]"), trade)


def trade_for(title, codes):
    # specific trades come first, general contracting after them
    return next((t for t in _T if fits(title, codes, t)), None)


def build(con, today=None):
    today = today or date.today()
    since = date(today.year - YEARS_BACK, today.month, 1).isoformat()
    trades, seen = {}, set()
    for r in con.execute(
            "select title, unspsc_codes, awarded_at, winner, winning_price_cents p from results "
            "where winning_price_cents >= ? and awarded_at between ? and ? order by awarded_at desc, title",
            (MIN_CENTS, since, today.isoformat())):
        trade = trade_for(r["title"], json.loads(r["unspsc_codes"] or "[]"))
        if not trade:
            continue
        title = clean_title(r["title"])
        key = (title.lower(), r["p"])
        if key in seen:
            continue
        seen.add(key)
        winner = r["winner"] if r["winner"] and COMPANY.search(r["winner"]) else ""  # businesses only, never a person's name
        trades.setdefault(trade, []).append(
            [round(r["p"] / 100), r["awarded_at"][:7], title[:110], winner[:60]])
    trades = {k: v for k, v in trades.items() if len(v) >= MIN_JOBS}
    return {"as_of": today.isoformat(), "since": since, "total": sum(map(len, trades.values())),
            "columns": ["dollars", "month", "title", "winner"], "trades": trades}


def export(con, path, today=None):
    data = build(con, today)
    lines = ",\n".join(f" {json.dumps(k)}: [\n" + ",\n".join("  " + json.dumps(j, ensure_ascii=False) for j in v) + "\n ]"
                       for k, v in data["trades"].items())
    head = {k: v for k, v in data.items() if k != "trades"}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes((json.dumps(head, ensure_ascii=False)[:-1] + ',\n"trades": {\n' + lines + "\n}}\n").encode("utf-8"))
    return data
