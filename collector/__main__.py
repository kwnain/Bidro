"""Bidro collector command line.

  python -m collector run [--dry-run] [--file PATH] [--full]   collect tenders
  python -m collector columns [--file PATH]                    print the file's column names
  python -m collector seed-test-business                       add the test roofer (sends to TEST_EMAIL)
  python -m collector match [--date YYYY-MM-DD]                match tenders for every active business
  python -m collector label-me [--limit 50]                    export tenders for you to mark by hand
  python -m collector score-labels PATH                        check the matcher against your marks
  python -m collector email-preview [--date YYYY-MM-DD]        write the alert emails to data/previews/
  python -m collector send-test                                send the latest preview to TEST_EMAIL only
"""
import argparse
import csv
import os
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import yaml

from . import canadabuys, db, matcher, opendata

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("BIDRO_DATA", ROOT / "data"))
DB_PATH = Path(os.environ.get("BIDRO_DB", DATA / "bidro.sqlite"))


def load_env():
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


def load_sources():
    return yaml.safe_load((Path(__file__).parent / "sources.yaml").read_text(encoding="utf-8"))


def cmd_run(args):
    sources = load_sources()
    src = next(s for s in sources if s["id"] == "canadabuys_tenders")
    if src["status"] != "on":
        print("canadabuys_tenders is not on; nothing to do.")
        return 0
    if args.file:
        text = Path(args.file).read_text(encoding="utf-8-sig")
    else:
        url = src["full_url"] if args.full else src["url"]
        print(f"Downloading {url}")
        text = canadabuys.download(url)
    tenders = canadabuys.parse(text)
    print(f"Parsed {len(tenders)} tenders.")
    if args.dry_run:
        for t in tenders[:10]:
            print(f"- {t['source_ref']} | {t['title'][:70]} | {t['regions']} | closes {t['closes_at']}")
        return 0
    con = db.connect(DB_PATH)
    db.sync_sources(con, sources)
    run = db.start_run(con)
    counts = {"new": 0, "updated": 0, "same": 0}
    try:
        for t in tenders:
            counts[db.upsert_tender(con, t)] += 1
        con.execute("update sources set last_success_at=?, last_error=null where id=?", (db.now(), src["id"]))
        con.commit()
        for s in [] if args.file else _open_data_on(sources):
            print(f"Reading {s['name']}")
            opendata.collect(con, s, counts)
        db.finish_run(con, run, "ok", counts["new"], counts["updated"])
    except Exception as e:  # record and re-raise so the nightly log shows it
        db.finish_run(con, run, "failed", counts["new"], counts["updated"], [str(e)])
        raise
    print(f"New {counts['new']}, updated {counts['updated']}, unchanged {counts['same']}.")
    return 0


def cmd_columns(args):
    if args.file:
        text = Path(args.file).read_text(encoding="utf-8-sig")
    else:
        text = canadabuys.download(load_sources()[0]["url"])
    rows = canadabuys.read_rows(text)
    headers = list(rows[0].keys()) if rows else []
    expected = set(canadabuys.COL.values())
    for h in headers:
        print(("  " if h in expected else "* ") + h)
    missing = sorted(expected - set(headers))
    if missing:
        print("\nExpected but missing (update COL in canadabuys.py):")
        for m in missing:
            print("  " + m)
    print("\n* = column we don't read yet")
    return 1 if missing else 0


def cmd_seed(args):
    email = os.environ.get("TEST_EMAIL")
    if not email:
        print("Set TEST_EMAIL in .env first.")
        return 1
    con = db.connect(DB_PATH)
    if con.execute("select 1 from businesses where email=?", (email,)).fetchone():
        print("Test business already exists.")
        return 0
    bid = db.new_id()
    con.execute(
        """insert into businesses (id, business_name, contact_name, email, language, unsubscribe_token, created_at)
           values (?,?,?,?,?,?,?)""",
        (bid, "Test Roofing Co.", "Test", email, "en", db.new_id(), db.now()),
    )
    con.execute(
        """insert into preferences (business_id, trades, provinces, skip_keywords, max_contract_value_cents)
           values (?,?,?,?,?)""",
        (bid, db.j(["roofing"]), db.j(["ON"]), db.j([]), None),
    )
    con.commit()
    print(f"Added Test Roofing Co. ({email}), roofing, Ontario.")
    return 0


RUN_DAYS = (0, 3)  # alerts go out Monday and Thursday (2026-12-20 decision)


def _day(s):
    """A date from YYYY-MM-DD, "next" (the next Monday or Thursday after today), or today."""
    if s == "next":
        d = date.today() + timedelta(days=1)
        while d.weekday() not in RUN_DAYS:
            d += timedelta(days=1)
        return d
    return date.fromisoformat(s) if s else date.today()


def cmd_match(args):
    con = db.connect(DB_PATH)
    today = _day(args.date)
    for b in con.execute("select id, business_name from businesses where status='active'").fetchall():
        picked, extra = matcher.run_for_business(con, b["id"], today)
        print(f"{b['business_name']}: {len(picked)} matches" + (f" (+{extra} more not sent)" if extra else ""))
        for m in picked:
            print(f"  {m['score']:>3} {m['section']:<12} {m['tender']['title'][:70]}")
    return 0


def cmd_label_me(args):
    con = db.connect(DB_PATH)
    rows = con.execute(
        "select source_ref, title, buyer, regions, unspsc_text from tenders where status='open' order by random() limit ?",
        (args.limit,),
    ).fetchall()
    out = DATA / "label-me.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["source_ref", "title", "buyer", "regions", "codes", "fits_roofer (yes/no)"])
        for r in rows:
            w.writerow([r["source_ref"], r["title"], r["buyer"], r["regions"], r["unspsc_text"], ""])
    print(f"Wrote {len(rows)} tenders to {out}. Fill in the last column with yes or no, then run score-labels.")
    return 0


def cmd_score_labels(args):
    con = db.connect(DB_PATH)
    prefs = {"trades": ["roofing"], "provinces": ["ON"]}
    today = _day(args.date)
    yes_hit = yes_total = no_sent = no_total = 0
    misses, wrong = [], []
    with open(args.path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            label = (r.get("fits_roofer (yes/no)") or "").strip().lower()
            if label not in ("yes", "no"):
                continue
            row = con.execute("select * from tenders where source_ref=?", (r["source_ref"],)).fetchone()
            if not row:
                continue
            pts, _ = matcher.score(matcher.tender_from_row(row), prefs, today)
            sent = pts >= matcher.SEND_LINE
            if label == "yes":
                yes_total += 1
                yes_hit += sent
                if not sent:
                    misses.append(row["title"])
            else:
                no_total += 1
                no_sent += sent
                if sent:
                    wrong.append(row["title"])
    print(f"Caught {yes_hit} of {yes_total} you marked yes (need 8 of 10 or better).")
    print(f"Sent {no_sent} of {no_total} you marked no (need 1 of 10 or fewer).")
    for t in misses:
        print("  missed: " + t)
    for t in wrong:
        print("  wrongly sent: " + t)
    ok = yes_total and yes_hit / yes_total >= 0.8 and (not no_total or no_sent / no_total <= 0.1)
    print("PASS" if ok else "NOT YET")
    return 0 if ok else 1


def cmd_email_preview(args):
    from . import emailer
    con = db.connect(DB_PATH)
    paths = emailer.preview_all(con, _day(args.date), DATA / "previews")
    for p in paths:
        print("Wrote " + str(p))
    return 0


def cmd_send_test(args):
    from . import emailer
    return emailer.send_latest_preview(DATA / "previews")


def _award_texts(args, src):
    if args.file:
        return [Path(args.file).read_text(encoding="utf-8-sig")]
    urls = src.get("files") or []
    if args.latest:
        urls = urls[:1]
    texts = []
    for url in urls:
        print(f"Downloading {url}")
        texts.append(canadabuys.download(url, timeout=300))
    return texts


def cmd_award_columns(args):
    from . import awards
    src = next(s for s in load_sources() if s["id"] == "canadabuys_awards")
    args.latest = True
    text = _award_texts(args, src)[0]
    rows = canadabuys.read_rows(text)
    headers = list(rows[0].keys()) if rows else []
    print(f"{len(rows)} rows, {len(headers)} columns:")
    for h in headers:
        print("  " + h)
    print("\nWhat Bidro reads from each column (empty = not found, stays blank):")
    for field, col in awards.detect_columns(headers).items():
        print(f"  {field:15} <- {col or '(not found)'}")
    return 0


def cmd_awards(args):
    from . import awards
    sources = load_sources()
    src = next(s for s in sources if s["id"] == "canadabuys_awards")
    if src["status"] != "on":
        print("canadabuys_awards is not on; nothing to do.")
        return 0
    con = db.connect(DB_PATH)
    db.sync_sources(con, sources)
    total = {"new": 0, "updated": 0}
    priced = tagged = 0
    for text in _award_texts(args, src):
        results, cols = awards.parse(text)
        for r in results:
            total[awards.upsert_result(con, r)] += 1
            priced += r["winning_price_cents"] is not None
            tagged += r["trade"] is not None
        con.commit()
    con.execute("update sources set last_success_at=?, last_error=null where id=?", (db.now(), src["id"]))
    con.commit()
    print(f"Results new {total['new']}, updated {total['updated']}. With a price: {priced}. Matched to a trade: {tagged}.")
    return 0


def cmd_past(args):
    from . import awards
    con = db.connect(DB_PATH)
    row = con.execute("select * from tenders where source_ref=?", (args.ref,)).fetchone()
    if not row:
        print("No tender with that reference.")
        return 1
    t = matcher.tender_from_row(row)
    print(awards.lookup(con, t, args.trade, [], _day(args.date)) or "Not enough similar results.")
    return 0


def cmd_nightly(args):
    """The whole run: collect, load results, sync signups, match, build emails, send, log.

    Run it the evening before with --date next: emails are built for that day and Resend
    delivers them at 6 a.m. Eastern. With today's date (or no date) they go out right away.
    """
    from . import awards, emailer, supa
    today = _day(args.date)
    started = db.now()
    sources = load_sources()
    con = db.connect(DB_PATH)
    db.sync_sources(con, sources)
    run = db.start_run(con)
    errors, counts, results_new, sent = [], {"new": 0, "updated": 0, "same": 0}, 0, 0
    online = supa.configured()

    def step(name, fn):
        try:
            return fn()
        except Exception as e:  # one failed step doesn't stop the others; it goes in the log
            errors.append(f"{name}: {e}")
            print(f"[{name}] failed: {e}")
            return None

    tsrc = next(s for s in sources if s["id"] == "canadabuys_tenders")

    def collect():
        _collect_tenders(con, tsrc, counts)
    step("tenders", collect)
    for src in _open_data_on(sources):
        step(src["id"], lambda: opendata.collect(con, src, counts))

    asrc = next(s for s in sources if s["id"] == "canadabuys_awards")

    def load_awards():
        nonlocal results_new
        if asrc["status"] != "on" or not asrc.get("files"):
            return
        results, _ = awards.parse(canadabuys.download(asrc["files"][0], timeout=300))
        for r in results:
            results_new += awards.upsert_result(con, r) == "new"
        con.commit()
    step("awards", load_awards)

    if online:
        step("sources up", lambda: supa.push_sources(sources))
        step("signups down", lambda: supa.pull_businesses(con))
        step("answers down", lambda: supa.pull_responses(con))

    step("welcomes", lambda: do_welcomes(con, date.today(), online, tsrc, _open_data_on(sources)))
    if online:
        step("site numbers", lambda: _push_stats(con, date.today()))

    def match():
        for b in con.execute("select id, business_name from businesses where status='active'").fetchall():
            picked, extra = matcher.run_for_business(con, b["id"], today)
            print(f"{b['business_name']}: {len(picked)} matches" + (f" (+{extra} more)" if extra else ""))
    step("match", match)

    pushed = None
    if online:
        pushed = step("matches up", lambda: supa.push_unsent_matches(con))
    step("emails", lambda: emailer.preview_all(con, today, DATA / "previews"))

    def send():
        nonlocal sent
        if online and pushed is None:
            raise RuntimeError("matches did not reach Supabase, so email buttons would not work; nothing sent")
        hook = (lambda meta, day, rid, status: supa.record_send(meta["business_id"], "alert", day.isoformat(),
                                                                 meta["subject"], len(meta["match_ids"]), rid, status)) if online else None
        when = emailer.six_am_eastern(today) if today > date.today() else None
        sent, skipped = emailer.send_previews(con, today, DATA / "previews", on_sent=hook, scheduled_at=when)
        if when and sent:
            print(f"{sent} emails scheduled for {when} (6 a.m. Eastern).")
        if skipped:
            print(f"{skipped} emails held back (sending is off or the address isn't allowed yet).")
    step("send", send)

    status = "ok" if not errors else ("failed" if counts["new"] + counts["updated"] == 0 and not sent else "partial")
    db.finish_run(con, run, status, counts["new"], counts["updated"], errors)
    if online:
        step("log up", lambda: supa.record_run(started, status, counts["new"], counts["updated"], results_new, sent, errors))
    print(f"Run {status}: tenders new {counts['new']}, updated {counts['updated']}; results new {results_new}; "
          f"emails sent {sent}." + (f" Problems: {len(errors)}" if errors else ""))
    return 0 if status == "ok" else 1


def _collect_tenders(con, tsrc, counts=None):
    """Read every open federal tender into the local file and note when that last worked."""
    counts = counts if counts is not None else {"new": 0, "updated": 0, "same": 0}
    for t in canadabuys.parse(canadabuys.download(tsrc["full_url"])):
        counts[db.upsert_tender(con, t)] += 1
    con.execute("update sources set last_success_at=?, last_error=null where id=?", (db.now(), tsrc["id"]))
    con.commit()
    return counts


def _open_data_on(sources):
    """The open-data sources besides CanadaBuys that are switched on (Toronto, Quebec)."""
    return [s for s in sources if s["id"] in opendata.READERS and s["status"] == "on"]


def _tenders_fresh(con, tsrc, hours=20):
    row = con.execute("select last_success_at from sources where id=?", (tsrc["id"],)).fetchone()
    if not row or not row["last_success_at"]:
        return False
    last = datetime.fromisoformat(row["last_success_at"].replace("Z", "+00:00"))
    if last.tzinfo is None:
        last = last.replace(tzinfo=timezone.utc)
    return datetime.now(timezone.utc) - last < timedelta(hours=hours)


def do_welcomes(con, today, online, tsrc, more=()):
    """Send each new signup its welcome email: the tenders open right now that fit them.

    A signup is new until it has a sent welcome or alert, in the local file and (when online) in Supabase.
    Signups that can't be emailed yet (sending off, or not on the allowed list) wait for a later run.
    """
    from . import emailer, supa
    done = set()
    if online:
        supa.pull_businesses(con)
        supa.pull_responses(con)
        done = supa.welcomed_ids()
    done |= {r[0] for r in con.execute(
        "select distinct business_id from sends where status='sent' and kind in ('welcome','alert')")}
    todo = [dict(b) for b in con.execute("select * from businesses where status='active'")
            if b["id"] not in done and emailer.can_send_to(b["email"])]
    if not todo:
        return 0
    if not _tenders_fresh(con, tsrc):
        _collect_tenders(con, tsrc)
    for src in more:
        if not _tenders_fresh(con, src):
            try:
                opendata.collect(con, src)
            except Exception as e:  # the welcome still goes out, with what was read last time
                con.rollback()
                print(f"[{src['id']}] failed: {e}")
    hook = None
    if online:
        hook = lambda b, day, subject, n, rid, status: supa.record_send(
            b["id"], "welcome", day.isoformat(), subject, n, rid, status)
    sent = 0
    for b in todo:
        matcher.run_for_business(con, b["id"], today)
        if online:
            supa.push_unsent_matches(con)  # the email's buttons need these first; raises if it fails
        if emailer.send_welcome(con, b, today, on_sent=hook, match=False) == "sent":
            sent += 1
    print(f"Welcome emails sent: {sent} of {len(todo)}.")
    return sent


def _push_stats(con, today):
    from . import supa
    stats = matcher.open_counts(con, today)
    supa.put_stat("open_by_trade", stats)
    return stats


def cmd_prices_export(args):
    """Rebuild the past prices shown on the website, from the award notices already collected."""
    from pathlib import Path
    from . import prices
    con = db.connect(DB_PATH)
    path = Path(__file__).resolve().parent.parent / "web" / "src" / "data" / "prices.json"
    d = prices.export(con, path)
    print(f"{d['total']} contracts in {len(d['trades'])} trades saved to {path}")
    return 0


def cmd_stats_push(args):
    con = db.connect(DB_PATH)
    stats = _push_stats(con, date.today())
    print(f"Open tenders shown on the site: {stats['total']} in total.")
    return 0


def numbers_report(data, today):
    """The weekly numbers as plain text: sign-ups by week and by source, referrals, emails, answers."""
    from collections import Counter
    biz, sends, answers = data["businesses"], data["sends"], data["answers"]
    monday = lambda d: d - timedelta(days=d.weekday())
    week = Counter(monday(date.fromisoformat(b["created_at"][:10])) for b in biz)
    lines = ["SIGN-UPS BY WEEK (week starting Monday)"]
    for i in range(7, -1, -1):
        w = monday(today) - timedelta(weeks=i)
        lines.append(f"  {w}  {week.get(w, 0)}")
    def where(b):
        if b.get("referred_by"):
            return "referral"
        return " / ".join(x for x in (b.get("source"), b.get("medium"), b.get("campaign")) if x) or "unknown (before tracking)"
    lines += ["", "WHERE SIGN-UPS CAME FROM (all time)"]
    lines += [f"  {n:4}  {k}" for k, n in Counter(where(b) for b in biz).most_common()]
    refs = Counter(b["referred_by"] for b in biz if b.get("referred_by"))
    lines += ["", f"REFERRALS: {sum(refs.values())} sign-ups from {len(refs)} customers' links"]
    lines += [f"  {n:4}  from link {k}" for k, n in refs.most_common(10)]
    status = Counter(b["status"] for b in biz)
    lines += ["", f"CUSTOMERS: {status.get('active', 0)} active, {status.get('paused', 0)} paused, "
                  f"{status.get('unsubscribed', 0)} unsubscribed"]
    sent = Counter(x["kind"] for x in sends if x["status"] == "sent")
    failed = sum(1 for x in sends if x["status"] in ("failed", "bounced", "complained"))
    lines += [f"EMAILS SENT: {sent.get('welcome', 0)} welcome, {sent.get('alert', 0)} alerts, {failed} failed or bounced"]
    ans = Counter(a["response"] for a in answers)
    lines += [f"BUTTON ANSWERS: {ans.get('wants_help', 0)} want bid help, {ans.get('not_for_me', 0)} not for me"]
    return "\n".join(lines)


def cmd_numbers(args):
    from . import supa
    if not supa.configured():
        print("Supabase settings are missing.")
        return 1
    print(numbers_report(supa.numbers_data(), date.today()))
    return 0


def cmd_welcome(args):
    from . import supa
    sources = load_sources()
    con = db.connect(DB_PATH)
    db.sync_sources(con, sources)
    tsrc = next(s for s in sources if s["id"] == "canadabuys_tenders")
    do_welcomes(con, date.today(), supa.configured(), tsrc, _open_data_on(sources))
    return 0


def eastern_now():
    """The current time in Eastern Canada, as a naive datetime (same daylight rule as the emails)."""
    from . import emailer
    utc = datetime.now(timezone.utc).replace(tzinfo=None)
    summer = emailer.six_am_eastern(utc.date()).endswith("T10:00:00Z")
    return utc - timedelta(hours=4 if summer else 5)


ALERT_HOUR_ET = 4  # cloud alert runs start from 4 a.m. Eastern, so emails are in by 6


def cmd_cloud(args):
    """What GitHub runs every hour: welcomes for new signups, and on Monday and Thursday
    from 4 a.m. Eastern the alert run, once. Uses the online memory."""
    from . import emailer, supa
    if not supa.configured():
        print("Supabase settings are missing.")
        return 1
    et = eastern_now()
    task = args.task
    alerts_due = task == "alerts" or (task == "auto" and et.weekday() in RUN_DAYS and et.hour >= ALERT_HOUR_ET
                                      and not supa.alerts_ran_since(
                                          (et.replace(hour=0, minute=0, second=0, microsecond=0)
                                           + (datetime.now(timezone.utc).replace(tzinfo=None) - et)).isoformat() + "Z"))
    welcomes_due = task in ("auto", "welcome") and bool(
        {b["id"] for b in supa.active_businesses()
         if emailer.can_send_to(b["email"])} - supa.welcomed_ids())
    if not (alerts_due or welcomes_due):
        print(f"Nothing to do ({et:%a %H:%M} Eastern).")
        return 0
    if not supa.download_db(DB_PATH):
        print("No online memory yet. Run 'python -m collector db-push' once from the laptop.")
        return 1
    code = 0
    try:
        if welcomes_due:
            cmd_welcome(args)
        if alerts_due:
            code = cmd_nightly(argparse.Namespace(date=et.date().isoformat()))
    finally:
        supa.upload_db(DB_PATH)  # always save what was sent, even after a failure
    return code


def cmd_db_push(args):
    from . import supa
    supa.upload_db(DB_PATH)
    print(f"Uploaded {DB_PATH.name} ({DB_PATH.stat().st_size // 1024} KB) to Supabase Storage.")
    return 0


def cmd_db_pull(args):
    from . import supa
    print("Downloaded." if supa.download_db(DB_PATH) else "There is no online copy yet.")
    return 0


def main(argv=None):
    load_env()
    p = argparse.ArgumentParser(prog="collector")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--dry-run", action="store_true")
    r.add_argument("--file")
    r.add_argument("--full", action="store_true", help="read all open notices, not just new ones")
    c = sub.add_parser("columns")
    c.add_argument("--file")
    sub.add_parser("seed-test-business")
    m = sub.add_parser("match")
    m.add_argument("--date")
    lm = sub.add_parser("label-me")
    lm.add_argument("--limit", type=int, default=50)
    sl = sub.add_parser("score-labels")
    sl.add_argument("path")
    sl.add_argument("--date")
    ep = sub.add_parser("email-preview")
    ep.add_argument("--date")
    sub.add_parser("send-test")
    ac = sub.add_parser("award-columns")
    ac.add_argument("--file")
    aw = sub.add_parser("awards")
    aw.add_argument("--file")
    aw.add_argument("--latest", action="store_true", help="only this fiscal year's file")
    ng = sub.add_parser("nightly")
    ng.add_argument("--date")
    ng.add_argument("--online-db", action="store_true", help="use the online memory: fetch it first, save it after")
    wl = sub.add_parser("welcome")
    wl.add_argument("--online-db", action="store_true", help="use the online memory: fetch it first, save it after")
    cl = sub.add_parser("cloud")
    cl.add_argument("--task", choices=["auto", "welcome", "alerts"], default="auto")
    sub.add_parser("db-push")
    sub.add_parser("stats-push")
    sub.add_parser("prices-export")
    sub.add_parser("numbers")
    sub.add_parser("db-pull")
    pa = sub.add_parser("past")
    pa.add_argument("ref")
    pa.add_argument("--trade", default="roofing")
    pa.add_argument("--date")
    args = p.parse_args(argv)
    handler = {
        "run": cmd_run, "columns": cmd_columns, "seed-test-business": cmd_seed, "match": cmd_match,
        "label-me": cmd_label_me, "score-labels": cmd_score_labels,
        "email-preview": cmd_email_preview, "send-test": cmd_send_test,
        "award-columns": cmd_award_columns, "awards": cmd_awards, "past": cmd_past,
        "nightly": cmd_nightly, "welcome": cmd_welcome, "cloud": cmd_cloud,
        "db-push": cmd_db_push, "db-pull": cmd_db_pull, "stats-push": cmd_stats_push, "prices-export": cmd_prices_export, "numbers": cmd_numbers,
    }[args.cmd]
    if getattr(args, "online_db", False):
        from . import supa
        if not supa.download_db(DB_PATH):
            print("No online memory yet. Run 'python -m collector db-push' once first.")
            return 1
        try:
            return handler(args)
        finally:
            supa.upload_db(DB_PATH)
    return handler(args)


if __name__ == "__main__":
    sys.exit(main())
