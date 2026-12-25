"""Local SQLite database for phases 1 to 3.

Table and column names match supabase/migrations/0001_init.sql so the switch to
Supabase in phase 2 on the home PC is a swap of this module, not a rewrite.
Array columns are stored as JSON text here.
"""
import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
create table if not exists sources (
  id text primary key, name text not null, url text not null default '',
  method text not null, status text not null default 'off',
  credit_line text, terms_note text, last_success_at text, last_error text
);
create table if not exists tenders (
  id text primary key, source_id text not null references sources(id),
  source_ref text not null, buyer text not null, title text not null,
  description text, posting_url text not null, province text, city text,
  regions text not null default '[]',
  unspsc_codes text not null default '[]', unspsc_text text,
  category text, language text, published_at text, closes_at text,
  site_meeting_at text, site_meeting_mandatory integer,
  estimated_value_cents integer, addenda_count integer not null default 0,
  content_hash text, status text not null default 'open',
  first_seen_at text not null, last_changed_at text not null,
  unique (source_id, source_ref)
);
create table if not exists businesses (
  id text primary key, business_name text not null, contact_name text not null,
  email text not null unique, language text not null default 'en',
  status text not null default 'active', unsubscribe_token text not null,
  created_at text not null
);
create table if not exists preferences (
  business_id text primary key references businesses(id),
  trades text not null default '[]', provinces text not null default '[]',
  include_keywords text not null default '[]', skip_keywords text not null default '[]',
  learned_skip_keywords text not null default '[]', max_contract_value_cents integer
);
create table if not exists matches (
  id text primary key, business_id text not null, tender_id text not null,
  score integer not null, reasons text not null default '[]', note text,
  past_results_line text, section text, send_id integer,
  action_token text not null, response text not null default 'none',
  not_for_me_reason text, responded_at text, created_at text not null,
  unique (business_id, tender_id)
);
create table if not exists sends (
  id integer primary key autoincrement, business_id text not null, kind text not null,
  send_date text not null, subject text not null, match_count integer not null default 0,
  status text not null default 'queued', sent_at text, created_at text not null
);
create unique index if not exists one_alert_per_day on sends (business_id, send_date) where kind = 'alert';
create table if not exists collector_runs (
  id integer primary key autoincrement, started_at text not null, finished_at text,
  status text not null default 'running', tenders_new integer not null default 0,
  tenders_updated integer not null default 0, results_new integer not null default 0,
  emails_sent integer not null default 0, errors text not null default '[]'
);
create table if not exists results (
  id text primary key, source_id text not null, source_ref text not null,
  tender_id text, buyer text not null, title text not null, province text, city text,
  unspsc_codes text not null default '[]', trade text, awarded_at text, winner text,
  winning_price_cents integer, bidder_count integer, all_prices_cents text,
  source_url text not null, first_seen_at text not null,
  unique (source_id, source_ref)
);
create index if not exists results_lookup_idx on results (trade, province, awarded_at);
create table if not exists notes_spend (
  month text primary key, usd real not null default 0
);
"""


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect(path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    cols = {r[1] for r in con.execute("pragma table_info(businesses)")}
    if "referral_code" not in cols:  # added 2026-12-20 for referral links
        con.execute("alter table businesses add column referral_code text")
        con.commit()
    return con


def new_id():
    return str(uuid.uuid4())


def j(value):
    return json.dumps(value, ensure_ascii=False)


def unj(text):
    return json.loads(text) if text else []


def sync_sources(con, sources):
    for s in sources:
        con.execute(
            """insert into sources (id, name, url, method, status, credit_line, terms_note)
               values (?,?,?,?,?,?,?)
               on conflict(id) do update set name=excluded.name, url=excluded.url,
                 method=excluded.method, status=excluded.status,
                 credit_line=excluded.credit_line, terms_note=excluded.terms_note""",
            (s["id"], s["name"], s.get("url") or "", s["method"], s["status"],
             s.get("credit_line"), s.get("terms_note")),
        )
    con.commit()


def upsert_tender(con, t):
    """Insert or update one tender. Returns 'new', 'updated' or 'same'."""
    row = con.execute(
        "select id, content_hash from tenders where source_id=? and source_ref=?",
        (t["source_id"], t["source_ref"]),
    ).fetchone()
    stamp = now()
    cols = ["buyer", "title", "description", "posting_url", "province", "city", "regions",
            "unspsc_codes", "unspsc_text", "category", "language", "published_at", "closes_at",
            "estimated_value_cents", "addenda_count", "content_hash", "status"]
    vals = [j(t[c]) if c in ("regions", "unspsc_codes") else t.get(c) for c in cols]
    if row is None:
        con.execute(
            f"""insert into tenders (id, source_id, source_ref, {', '.join(cols)}, first_seen_at, last_changed_at)
                values (?,?,?,{','.join('?' * len(cols))},?,?)""",
            [new_id(), t["source_id"], t["source_ref"], *vals, stamp, stamp],
        )
        return "new"
    if row["content_hash"] == t["content_hash"]:
        return "same"
    con.execute(
        f"""update tenders set {', '.join(c + '=?' for c in cols)}, last_changed_at=? where id=?""",
        [*vals, stamp, row["id"]],
    )
    return "updated"


def start_run(con):
    cur = con.execute("insert into collector_runs (started_at) values (?)", (now(),))
    con.commit()
    return cur.lastrowid


def finish_run(con, run_id, status, new=0, updated=0, errors=()):
    con.execute(
        """update collector_runs set finished_at=?, status=?, tenders_new=?, tenders_updated=?, errors=?
           where id=?""",
        (now(), status, new, updated, j(list(errors)), run_id),
    )
    con.commit()
