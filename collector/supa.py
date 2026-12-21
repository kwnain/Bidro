"""Keep the home PC's local database and Supabase in step (phase 5).

The home PC does the heavy work in its local SQLite file. Supabase holds what the
website needs: signups (read here), and the tenders and matches behind the email
buttons (written here). Button answers come back from Supabase into the local file.

Uses the service key, so this runs only on the home PC. Never put that key in web/.
"""
import json
import os
import urllib.error
import urllib.parse
import urllib.request

from . import db

TENDER_COLS = ["id", "source_id", "source_ref", "buyer", "title", "description", "posting_url", "province",
               "city", "unspsc_codes", "category", "published_at", "closes_at", "estimated_value_cents",
               "addenda_count", "content_hash", "status", "first_seen_at", "last_changed_at"]
MATCH_COLS = ["id", "business_id", "tender_id", "score", "reasons", "note", "past_results_line",
              "section", "action_token", "created_at"]  # never the answer columns: those belong to the customer


def configured():
    return bool(os.environ.get("SUPABASE_URL") and os.environ.get("SUPABASE_SERVICE_KEY"))


def _req(method, path, body=None, params=None, prefer=None):
    base = os.environ["SUPABASE_URL"].rstrip("/") + "/rest/v1/" + path
    if params:
        base += "?" + urllib.parse.urlencode(params, safe="(),.*:")
    key = os.environ["SUPABASE_SERVICE_KEY"]
    headers = {"apikey": key, "Authorization": f"Bearer {key}", "Content-Type": "application/json"}
    if prefer:
        headers["Prefer"] = prefer
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(base, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            raw = resp.read()
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Supabase {method} {path}: {e.code} {e.read()[:300]!r}") from None
    return json.loads(raw) if raw else None


def _upsert(table, rows, conflict):
    for i in range(0, len(rows), 500):
        _req("POST", table, rows[i:i + 500], {"on_conflict": conflict},
             "resolution=merge-duplicates,return=minimal")


def push_sources(sources):
    rows = [{"id": s["id"], "name": s["name"], "url": s.get("url") or "", "method": s["method"],
             "status": s.get("status", "off"), "credit_line": s.get("credit_line"),
             "terms_note": s.get("terms_note")} for s in sources]
    _upsert("sources", rows, "id")


def pull_businesses(con):
    """Copy signups and their settings from Supabase into the local file. Returns how many are active."""
    biz = _req("GET", "businesses", params={"select": "id,business_name,contact_name,email,language,status,unsubscribe_token,created_at,referral_code"})
    prefs = {p["business_id"]: p for p in _req("GET", "preferences", params={"select": "*"})}
    for b in biz:
        con.execute(
            """insert into businesses (id, business_name, contact_name, email, language, status, unsubscribe_token, created_at,
                 referral_code) values (?,?,?,?,?,?,?,?,?)
               on conflict(id) do update set business_name=excluded.business_name, contact_name=excluded.contact_name,
                 email=excluded.email, language=excluded.language, status=excluded.status,
                 unsubscribe_token=excluded.unsubscribe_token, referral_code=excluded.referral_code""",
            (b["id"], b["business_name"], b["contact_name"], b["email"], b["language"], b["status"],
             b["unsubscribe_token"], b["created_at"], b.get("referral_code")))
        p = prefs.get(b["id"]) or {}
        con.execute(
            """insert into preferences (business_id, trades, provinces, include_keywords, skip_keywords,
                 learned_skip_keywords, max_contract_value_cents) values (?,?,?,?,?,?,?)
               on conflict(business_id) do update set trades=excluded.trades, provinces=excluded.provinces,
                 include_keywords=excluded.include_keywords, skip_keywords=excluded.skip_keywords,
                 learned_skip_keywords=excluded.learned_skip_keywords,
                 max_contract_value_cents=excluded.max_contract_value_cents""",
            (b["id"], db.j(p.get("trades") or []), db.j(p.get("provinces") or []),
             db.j(p.get("include_keywords") or []), db.j(p.get("skip_keywords") or []),
             db.j(p.get("learned_skip_keywords") or []), p.get("max_contract_value_cents")))
    con.commit()
    return sum(1 for b in biz if b["status"] == "active")


def pull_responses(con):
    """Bring 'not for me' and 'bid help' answers from the email buttons into the local file."""
    rows = _req("GET", "matches", params={"select": "id,response,not_for_me_reason,responded_at",
                                          "response": "neq.none"})
    for r in rows:
        con.execute("update matches set response=?, not_for_me_reason=?, responded_at=? where id=?",
                    (r["response"], r["not_for_me_reason"], r["responded_at"], r["id"]))
    con.commit()
    return len(rows)


def push_unsent_matches(con):
    """Send Supabase the tenders and matches behind today's email buttons, before the email goes out."""
    ms = [dict(r) for r in con.execute("select * from matches where send_id is null")]
    if not ms:
        return 0
    tids = sorted({m["tender_id"] for m in ms})
    tenders = []
    for tid in tids:
        t = dict(con.execute("select * from tenders where id=?", (tid,)).fetchone())
        row = {c: t.get(c) for c in TENDER_COLS}
        row["unspsc_codes"] = db.unj(t["unspsc_codes"]) or []
        tenders.append(row)
    _upsert("tenders", tenders, "source_id,source_ref")
    # Supabase may already hold a tender under its first id; use that id for the matches.
    ids = {}
    for t in tenders:
        got = _req("GET", "tenders", params={"select": "id", "source_id": f"eq.{t['source_id']}",
                                             "source_ref": f"eq.{t['source_ref']}"})
        ids[t["id"]] = got[0]["id"] if got else t["id"]
    rows = []
    for m in ms:
        row = {c: m.get(c) for c in MATCH_COLS}
        row["tender_id"] = ids.get(m["tender_id"], m["tender_id"])
        row["reasons"] = db.unj(m["reasons"]) or []
        rows.append(row)
    _upsert("matches", rows, "business_id,tender_id")
    return len(rows)


def record_send(business_id, kind, send_date, subject, match_count, resend_id, status):
    _req("POST", "sends", [{"business_id": business_id, "kind": kind, "send_date": send_date, "subject": subject,
                            "match_count": match_count, "resend_id": resend_id, "status": status,
                            "sent_at": db.now() if status == "sent" else None}], prefer="return=minimal")


def record_run(started_at, status, tenders_new, tenders_updated, results_new, emails_sent, errors):
    _req("POST", "collector_runs", [{"started_at": started_at, "finished_at": db.now(), "status": status,
                                     "tenders_new": tenders_new, "tenders_updated": tenders_updated,
                                     "results_new": results_new, "emails_sent": emails_sent,
                                     "errors": errors}], prefer="return=minimal")


# ---------- the run's memory, kept online (2026-12-20) ----------
# The local SQLite file (tenders seen, matches, what was emailed) lives in a private Supabase
# Storage bucket, so a run from GitHub or from the laptop picks up where the last one stopped.
BUCKET = "collector"
DB_OBJECT = "bidro.sqlite"


def _storage(method, path, data=None, headers=None, timeout=300):
    key = os.environ["SUPABASE_SERVICE_KEY"]
    h = {"apikey": key, "Authorization": f"Bearer {key}"}
    h.update(headers or {})
    req = urllib.request.Request(os.environ["SUPABASE_URL"].rstrip("/") + "/storage/v1/" + path,
                                 data=data, method=method, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def ensure_bucket():
    try:
        _storage("POST", "bucket", json.dumps({"id": BUCKET, "name": BUCKET, "public": False}).encode(),
                 {"Content-Type": "application/json"})
    except urllib.error.HTTPError as e:
        if e.code not in (400, 409):  # 400/409: it already exists
            raise


def download_db(path):
    """Fetch the online copy over the local file. Returns False if there is no online copy yet."""
    try:
        data = _storage("GET", f"object/{BUCKET}/{DB_OBJECT}")
    except urllib.error.HTTPError as e:
        if e.code in (400, 404):
            return False
        raise
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".download")
    tmp.write_bytes(data)
    os.replace(tmp, path)
    return True


def upload_db(path):
    import sqlite3
    con = sqlite3.connect(path)
    con.execute("pragma wal_checkpoint(TRUNCATE)")  # make sure everything is in the one file
    con.close()
    ensure_bucket()
    _storage("POST", f"object/{BUCKET}/{DB_OBJECT}", path.read_bytes(),
             {"Content-Type": "application/octet-stream", "x-upsert": "true"})


def active_businesses():
    return _req("GET", "businesses", params={"select": "id,email", "status": "eq.active"})


def welcomed_ids():
    """Businesses that already got a welcome or an alert, as Supabase recorded it."""
    rows = _req("GET", "sends", params={"select": "business_id", "kind": "in.(welcome,alert)", "status": "eq.sent"})
    return {r["business_id"] for r in rows}


def alerts_ran_since(utc_iso):
    """True if an alert run (ok or partial) started at or after this UTC time."""
    rows = _req("GET", "collector_runs", params={"select": "id", "started_at": f"gte.{utc_iso}",
                                                 "status": "in.(ok,partial)", "limit": "1"})
    return bool(rows)


def put_stat(key, value):
    """Save one number set for the website (see site_stats in 0003_tracking.sql)."""
    _req("POST", "site_stats", body=[{"key": key, "value": value, "updated_at": db.now()}],
         params={"on_conflict": "key"}, prefer="resolution=merge-duplicates")


def numbers_data():
    """Everything the weekly numbers report needs, read-only."""
    return {
        "businesses": _req("GET", "businesses", params={
            "select": "id,status,created_at,source,medium,campaign,referral_code,referred_by"}),
        "sends": _req("GET", "sends", params={"select": "kind,status,send_date,match_count"}),
        "answers": _req("GET", "matches", params={"select": "response,responded_at", "response": "neq.none"}),
    }
