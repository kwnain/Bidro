"""Read the CanadaBuys tender notice open data file (Open Government Licence - Canada).

Column names come from the CanadaBuys data dictionary. Each English column ends
in -eng; a few shared columns have no language suffix. When the first real file
is downloaded, `python -m collector columns` prints its headers so any change
can be caught before parsing.
"""
import csv
import hashlib
import io
import re
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

USER_AGENT = "Bidro-collector/0.1 (public tender alerts; contact via bidro.ca)"
EST = timezone(timedelta(hours=-5))  # closing times are published in UTC-05:00 all year

COL = {
    "ref": "referenceNumber-numeroReference",
    "solicitation": "solicitationNumber-numeroSollicitation",
    "title": "title-titre-eng",
    "title_fr": "title-titre-fra",
    "description": "tenderDescription-descriptionAppelOffres-eng",
    "buyer": "contractingEntityName-nomEntitContractante-eng",
    "buyer_city": "contractingEntityAddressCity-entiteContractanteAdresseVille-eng",
    "buyer_province": "contractingEntityAddressProvince-entiteContractanteAdresseProvince-eng",
    "end_user": "endUserEntitiesName-nomEntitesUtilisateurFinal-eng",
    "url": "noticeURL-URLavis-eng",
    "published": "publicationDate-datePublication",
    "closes": "tenderClosingDate-appelOffresDateCloture",
    "amendments": "amendmentNumber-numeroModification",
    "status": "tenderStatus-appelOffresStatut-eng",
    "category": "procurementCategory-categorieApprovisionnement",
    "unspsc": "unspsc",
    "unspsc_desc": "unspscDescription-eng",
    "gsin_desc": "gsinDescription-nibsDescription-eng",
    "regions_opp": "regionsOfOpportunity-regionAppelOffres-eng",
    "regions_del": "regionsOfDelivery-regionsLivraison-eng",
    "notice_type": "noticeType-avisType-eng",
}

PROVINCES = {
    "newfoundland": "NL", "labrador": "NL", "prince edward": "PE", "nova scotia": "NS",
    "new brunswick": "NB", "quebec": "QC", "québec": "QC", "ontario": "ON",
    "manitoba": "MB", "saskatchewan": "SK", "alberta": "AB", "british columbia": "BC",
    "yukon": "YT", "northwest territories": "NT", "nunavut": "NU",
    "national capital region": "ON", "ncr": "ON",
}
NATIONAL_WORDS = ("canada", "national", "all provinces", "world", "foreign")

CATEGORY = {"CNST": "construction", "GD": "goods", "SRV": "services", "SRVTGD": "services"}
STATUS = {"open": "open", "expired": "closed", "cancelled": "cancelled", "canceled": "cancelled"}

DESCRIPTION_LIMIT = 600  # a short excerpt only, never the full notice


MIN_GAP_SECONDS = 5  # CLAUDE.md: one request every few seconds per site
_last_request = {}  # host -> time.monotonic() of the last request


def _wait_turn(url):
    host = urllib.parse.urlsplit(url).netloc
    last = _last_request.get(host)
    if last is not None:
        wait = MIN_GAP_SECONDS - (time.monotonic() - last)
        if wait > 0:
            time.sleep(wait)
    _last_request[host] = time.monotonic()


def download(url, timeout=120):
    _wait_turn(url)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
    return raw.decode("utf-8-sig", errors="replace")


def read_rows(text):
    return list(csv.DictReader(io.StringIO(text)))


def _get(row, key):
    return (row.get(COL[key]) or "").strip()


def split_list(value):
    """Split a multi-value cell: entries start with '*' and/or sit on separate lines."""
    parts = re.split(r"[\r\n]+|\*", value or "")
    return [p.strip().strip(",;").strip() for p in parts if p.strip().strip(",;").strip()]


def regions_to_provinces(text):
    """Return province codes, or ['CA'] when the notice is open across Canada."""
    if not text:
        return []
    low = text.lower()
    found = sorted({code for name, code in PROVINCES.items() if name in low})
    if not found and any(w in low for w in NATIONAL_WORDS):
        return ["CA"]
    return found


def parse_closing(value):
    value = (value or "").strip()
    if not value:
        return None
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(value, fmt).replace(tzinfo=EST).isoformat()
        except ValueError:
            continue
    return None


def parse_date(value):
    value = (value or "").strip()[:10]
    try:
        return datetime.strptime(value, "%Y-%m-%d").date().isoformat()
    except ValueError:
        return None


def short(text, limit=DESCRIPTION_LIMIT):
    text = re.sub(r"\s+", " ", text or "").strip()
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0]
    return cut + "..."


def to_tender(row, source_id="canadabuys_tenders"):
    ref = _get(row, "ref") or _get(row, "solicitation")
    title = _get(row, "title") or _get(row, "title_fr")
    if not ref or not title:
        return None
    codes = [c for c in (re.sub(r"\D", "", x) for x in split_list(_get(row, "unspsc"))) if len(c) == 8]
    unspsc_text = " | ".join(split_list(_get(row, "unspsc_desc")) + split_list(_get(row, "gsin_desc")))
    region_text = " ".join([_get(row, "regions_opp"), _get(row, "regions_del")])
    provinces = regions_to_provinces(region_text) or regions_to_provinces(_get(row, "buyer_province"))
    cats = [CATEGORY.get(c.upper()) for c in split_list(_get(row, "category"))]
    cats = [c for c in cats if c]
    try:
        addenda = int(float(_get(row, "amendments") or 0))
    except ValueError:
        addenda = 0
    t = {
        "source_id": source_id,
        "source_ref": ref,
        "buyer": _get(row, "buyer") or _get(row, "end_user") or "Government of Canada",
        "title": title,
        "description": short(_get(row, "description")),
        "posting_url": _get(row, "url") or "https://canadabuys.canada.ca/",
        "province": provinces[0] if len(provinces) == 1 else None,
        "city": _get(row, "buyer_city") or None,
        "regions": provinces,
        "unspsc_codes": codes,
        "unspsc_text": unspsc_text,
        "category": cats[0] if cats else None,
        "published_at": parse_date(_get(row, "published")),
        "closes_at": parse_closing(_get(row, "closes")),
        "estimated_value_cents": None,
        "addenda_count": addenda,
        "status": STATUS.get(_get(row, "status").lower(), "open"),
    }
    t["content_hash"] = hashlib.sha256(
        "|".join(str(t[k]) for k in ("title", "description", "closes_at", "addenda_count", "status", "posting_url")).encode()
    ).hexdigest()
    return t


def parse(text, source_id="canadabuys_tenders"):
    """Parse a whole file. Keeps one row per reference number (the last one wins)."""
    out = {}
    for row in read_rows(text):
        t = to_tender(row, source_id)
        if t:
            out[t["source_ref"]] = t
    return list(out.values())
