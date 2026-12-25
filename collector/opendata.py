"""Open bids published as open data by Toronto and Quebec (SEAO). Both licences allow business use with credit.

toronto_bids: one JSON file, updated daily. It has no title, no trade code, no closing time and no link
              per job, so the title is taken from the description and the email gives the document number.
seao:         one JSON file per week (Open Contracting format, French), usually added early Monday.
              Each file is read once; the first run reads the last few weeks to find jobs still open.
"""
import hashlib
import json
import re
from datetime import date, datetime

from . import canadabuys, db

SEAO_WEEKS_FIRST_RUN = 6
READ_SCHEMA = "create table if not exists files_read (source_id text, name text, read_at text, primary key (source_id, name))"

TORONTO_PORTAL = ("https://www.toronto.ca/business-economy/doing-business-with-the-city/"
                  "searching-bidding-on-city-contracts/toronto-bids-portal/#all")
# OTP = the city is selling something; RFI and REOI = questions to the market, not a job to bid on
TORONTO_SKIP_TYPES = {"OTP", "RFI", "REOI"}
TORONTO_CATEGORY = {"construction services": "construction", "goods and services": "services",
                    "goods & services": "services", "professional services": "services"}
SEAO_CATEGORY = {"works": "construction", "goods": "goods", "services": "services"}
SEAO_STATUS = {"active": "open", "cancelled": "cancelled", "withdrawn": "cancelled", "unsuccessful": "closed"}


def _hash(t):
    keys = ["description", "closes_at", "status", "posting_url"]
    if t["source_id"] != "toronto_bids":  # we write Toronto's titles; better wording must not look like a change
        keys.append("title")
    return hashlib.sha256("|".join(str(t[k]) for k in keys).encode()).hexdigest()


def _tender(**kw):
    t = {"description": "", "province": None, "city": None, "regions": [], "unspsc_codes": [], "unspsc_text": "",
         "category": None, "published_at": None, "closes_at": None, "estimated_value_cents": None,
         "addenda_count": 0, "status": "open"}
    t.update(kw)
    t["content_hash"] = _hash(t)
    return t


# ---------- Toronto ----------
# The descriptions open with the same legal phrases again and again. What is left is the job.
_LEAD = [re.compile(p, re.I) for p in (
    r"^.*?in brief summary,? the work is comprised of,? but not limited to[;:,]?\s*",
    r"^this (?:request for \w+|rf\w+|rft)\s*(?:\([^)]*\))?\s*is an invitation by the city.*?to submit bids for\s+(?!the performance)",
    r"^this rf\w+ is an invitation.*?the work for the project will be for\s+",
    r"^this rf\w+ is (?:to procure|for a)\s+",
    r"^the (?:city )?is undertaking this rf\w+ to\s+",
    r"^the city of toronto(?:’s|'s)? (?:water )?division is bringing forward an? requests? for tenders? for\s+",
    r"^the city of toronto(?:’s|'s) water division is bringing forward an? requests? for tenders? for\s+",
    r"^the city of toronto requires\s+",
    r"^the successful supplier is required to\s+",
    r"^(?:the )?work of this contract involves a variety of items,? including,? but not limited to[;:,]?\s*",
    r"^project works? may include,? but (?:is|are) not limited to,? the following[;:,]?\s*",
    r"^(?:the )?works? includes?,? but (?:is|are) not limited to,? the following[;:,]?\s*",
    r"^the scope of this rf\w+ (?:includes?\s+)?",
    r"^(?:negotiated )?requests? (?:for|of) (?:tenders?|proposals?|quotations?)\s*(?:\([^)]*\))?\s*(?:for|to)\s+",
    r"^quotations are invited for\s+",
    r"^for (?:the\s+)?",
    r"^(?:the )?provision of (?:all )?labour, materials?, equipment and supervision for\s+",
    r"^(?:the )?supply of all labour,? materials? and equipment necessary to\s+",
    r"^(?:the )?non-exclusive supply of all labour.*?(?:necessary to provide|needed to perform all operations related to(?: the)?|necessary to provide services for)\s+",
    r"^all-inclusive supply.*?necessary for\s+",
    r"^(?:the )?non-exclusive\s+",
    r"^services for\s+",
    r"^provide\s+",
)]
_TAIL = re.compile(r"\s*(?:,? as further (?:described|explained) in\b.*|,? on an as.and.when.required basis.*|"
                   r"\bfor (?:the )?city of toronto(?:’s|'s)?\b.*|\bto access the nrfp\b.*|,? in accordance with\b.*|"
                   r"\bthis request for\b.*|\ball work is located at\b.*|\bwith an address at\b.*)$", re.I)
_NO_TITLE = re.compile(r"^(?:please see ariba|it is the intention of the city|to prospective)", re.I)
# Only firms already on the city's list can bid on these
_CLOSED_LIST = re.compile(r"\bonly\b[^.]{0,60}\bpre-?\s?qualif|following pre-?\s?qualified (?:suppliers|firms)", re.I)


def toronto_title(desc, limit=110):
    """A short job title out of the city's description, or None when there isn't one in it."""
    t = re.sub(r"\s+", " ", (desc or "").replace("\u200b", " ")).strip()
    t = re.sub(r"\s*[\uf000-\uf0ff\u2022]\s*", ", ", t)  # bullets
    for _ in range(4):  # the phrases come stacked
        before = t
        for p in _LEAD:
            t = p.sub("", t, count=1).strip()
        if t == before:
            break
    t = _TAIL.sub("", t).strip()
    t = re.split(r"(?<=[a-z)]{3})\.\s+(?=[A-Z])", t)[0].strip(" .;:,-")
    t = re.sub(r"\s+,", ",", t)
    if len(t) < 8 or _NO_TITLE.match(t):
        return None
    if len(t) > limit:
        t = t[:limit].rsplit(" ", 1)[0].rstrip(" ,;:-") + "..."
    return t[:1].upper() + t[1:]


def parse_toronto(text, today=None):
    """Jobs a contractor can still bid on. The file also holds old rows, back to 2010."""
    today = (today or date.today()).isoformat()
    out = {}
    for r in json.loads(text):
        g = lambda k: str(r.get(k) or "").strip()
        ref, closes = g("Document Number"), canadabuys.parse_date(g("Submission Deadline"))
        kind, group, desc = g("RFx (Solicitation) Type").upper(), g("High Level Category"), g("Solicitation Document Description")
        if not ref or not closes or closes < today or kind in TORONTO_SKIP_TYPES or _CLOSED_LIST.search(desc):
            continue
        if g("NOIP (Notice of Intended Procurement) Type").lower().startswith("advanced"):
            continue  # a heads-up, not open for bids yet
        title = toronto_title(desc)
        if not title:
            continue  # nothing in the file says what the job is
        out[ref] = _tender(source_id="toronto_bids", source_ref=ref, buyer="City of Toronto", title=title,
                           description=canadabuys.short(desc), posting_url=TORONTO_PORTAL, province="ON", city="Toronto",
                           regions=["ON"], unspsc_text=group, category=TORONTO_CATEGORY.get(group.lower()),
                           published_at=canadabuys.parse_date(g("Issue Date")),
                           closes_at=closes, language="en")  # the file gives the day, not the time
    return list(out.values())


# ---------- Quebec (SEAO) ----------
def parse_seao(text):
    """Every public call for tenders in one weekly file. The last notice of the week wins (ids are timestamps)."""
    out = {}
    for r in sorted(json.loads(text).get("releases", []), key=lambda r: str(r.get("id") or "")):
        t = r.get("tender") or {}
        ref, title = r.get("ocid"), re.sub(r"\s+", " ", t.get("title") or "").strip()
        closes = (t.get("tenderPeriod") or {}).get("endDate")
        link = next((d.get("url") for d in t.get("documents") or [] if d.get("url")), None)
        # "selective" is by invitation or for firms already qualified
        if not ref or not title or not closes or not link or t.get("procurementMethod") != "open":
            continue
        buyer = next((p for p in r.get("parties") or [] if "buyer" in (p.get("roles") or [])), {})
        items = t.get("items") or []
        cls = [i.get("classification") or {} for i in items]
        kinds = list(t.get("additionalProcurementCategories") or [])
        names = [c.get("description") for c in cls if c.get("description")]
        out[ref] = _tender(source_id="seao", source_ref=ref, title=title, posting_url=link,
                           buyer=((r.get("buyer") or {}).get("name") or buyer.get("name") or "Organisme public").strip(" ."),
                           description="Catégorie : " + ", ".join(names) + "." if names else "",
                           province="QC", city=(buyer.get("address") or {}).get("locality"), regions=["QC"],
                           unspsc_codes=[c["id"] for c in cls if c.get("id")],
                           unspsc_text=" | ".join([i.get("description") or "" for i in items] + names + kinds),
                           category=SEAO_CATEGORY.get(t.get("mainProcurementCategory")),
                           published_at=canadabuys.parse_date((t.get("tenderPeriod") or {}).get("startDate") or ""),
                           closes_at=datetime.fromisoformat(closes).isoformat(),
                           status=SEAO_STATUS.get(t.get("status"), "closed"), language="fr")
    return list(out.values())


def seao_files(package_text):
    """(name, url) of the weekly files, oldest first."""
    rs = json.loads(package_text)["result"]["resources"]
    return sorted((r["name"], r["url"]) for r in rs
                  if r.get("format", "").upper() == "JSON" and re.fullmatch(r"hebdo_\d{8}_\d{8}\.json", r["name"]))


# ---------- saving ----------
def _save(con, tenders, counts, today):
    for t in tenders:
        known = con.execute("select 1 from tenders where source_id=? and source_ref=?",
                            (t["source_id"], t["source_ref"])).fetchone()
        if known or (t["status"] == "open" and t["closes_at"][:10] >= today.isoformat()):
            counts[db.upsert_tender(con, t)] += 1  # closed jobs we never had aren't worth keeping


def collect_toronto(con, src, counts, today):
    found = parse_toronto(canadabuys.download(src["file_url"]), today)
    _save(con, found, counts, today)
    # The file drops a job when the city cancels or awards it early. An empty file means a problem, not an empty city.
    if found:
        refs = {t["source_ref"] for t in found}
        for row in con.execute("select id, source_ref from tenders where source_id=? and status='open'", (src["id"],)).fetchall():
            if row["source_ref"] not in refs:
                con.execute("update tenders set status='closed' where id=?", (row["id"],))
        con.executemany("update tenders set status='open' where source_id=? and source_ref=?",  # back in the file
                        [(src["id"], ref) for ref in refs])


def collect_seao(con, src, counts, today):
    con.execute(READ_SCHEMA)
    files = seao_files(canadabuys.download(src["file_url"]))
    done = {r[0] for r in con.execute("select name from files_read where source_id=?", (src["id"],))}
    for name, url in files[-SEAO_WEEKS_FIRST_RUN:]:
        if name in done:
            continue
        _save(con, parse_seao(canadabuys.download(url, timeout=300)), counts, today)
        con.execute("insert into files_read values (?,?,?)", (src["id"], name, db.now()))
        con.commit()


READERS = {"toronto_bids": collect_toronto, "seao": collect_seao}


def collect(con, src, counts=None, today=None):
    """Read one open data source into the local file and note when that last worked."""
    counts = counts if counts is not None else {"new": 0, "updated": 0, "same": 0}
    READERS[src["id"]](con, src, counts, today or date.today())
    con.execute("update sources set last_success_at=?, last_error=null where id=?", (db.now(), src["id"]))
    con.commit()
    return counts
