from datetime import date
from pathlib import Path

import pytest

from collector import canadabuys, db, emailer, matcher

FIXTURE = Path(__file__).parent / "fixtures" / "canadabuys_synthetic.csv"
TODAY = date(2026, 12, 14)  # a Monday


@pytest.fixture
def con(tmp_path):
    c = db.connect(tmp_path / "t.sqlite")
    db.sync_sources(c, [{"id": "canadabuys_tenders", "name": "CB", "method": "open_data", "status": "on"}])
    return c


@pytest.fixture
def tenders():
    return {t["source_ref"]: t for t in canadabuys.parse(FIXTURE.read_text(encoding="utf-8"))}


def test_parse_dedupes_and_reads_fields(tenders):
    assert len(tenders) == 6
    t = tenders["SYN-0001"]
    assert t["regions"] == ["ON"] and t["province"] == "ON"
    assert t["unspsc_codes"] == ["30151500"]
    assert t["closes_at"] == "2027-01-15T14:00:00-05:00"
    assert t["category"] == "construction"
    assert tenders["SYN-0004"]["unspsc_codes"] == ["30151500", "72152600"]
    assert tenders["SYN-0005"]["regions"] == ["CA"]
    assert tenders["SYN-0006"]["status"] == "closed"
    assert tenders["SYN-0002"]["addenda_count"] == 1


def test_upsert_new_same_updated(con, tenders):
    t = tenders["SYN-0001"]
    assert db.upsert_tender(con, t) == "new"
    assert db.upsert_tender(con, t) == "same"
    changed = dict(t, addenda_count=2, content_hash="different")
    assert db.upsert_tender(con, changed) == "updated"


ROOFER = {"trades": ["roofing"], "provinces": ["ON"]}


def test_roofer_matches(tenders):
    score = lambda ref: matcher.score(tenders[ref], ROOFER, TODAY)[0]
    assert score("SYN-0001") >= matcher.SEND_LINE        # real roof job
    assert score("SYN-0002") < matcher.SEND_LINE         # rooftop units are HVAC
    assert score("SYN-0003") == 0                        # janitorial, Nova Scotia
    assert score("SYN-0004") == 0                        # closes in 2 business days
    assert score("SYN-0006") == 0                        # not open
    assert score("SYN-0005") < matcher.SEND_LINE         # furniture, all of Canada


def test_hvac_gets_rooftop_units(tenders):
    pts, _ = matcher.score(tenders["SYN-0002"], {"trades": ["plumbing_hvac"], "provinces": ["ON"]}, TODAY)
    assert pts >= matcher.SEND_LINE


def test_skip_word_drops(tenders):
    prefs = dict(ROOFER, skip_keywords=["bitumen"])
    assert matcher.score(tenders["SYN-0001"], prefs, TODAY) == (0, ["skip word: bitumen"])


def test_business_days():
    assert matcher.business_days_between(date(2026, 12, 11), date(2026, 12, 14)) == 1  # Fri to Mon
    assert matcher.business_days_between(TODAY, date(2026, 12, 16)) == 2


def _seed(con, email="me@example.com", lang="en"):
    bid = db.new_id()
    con.execute("""insert into businesses (id, business_name, contact_name, email, language, unsubscribe_token, created_at)
                   values (?,?,?,?,?,?,?)""", (bid, "Test Roofing Co.", "Test", email, lang, "tok", db.now()))
    con.execute("insert into preferences (business_id, trades, provinces) values (?,?,?)",
                (bid, db.j(["roofing"]), db.j(["ON"])))
    con.commit()
    return bid


def test_run_for_business_only_once(con, tenders):
    for t in tenders.values():
        db.upsert_tender(con, t)
    bid = _seed(con)
    picked, _ = matcher.run_for_business(con, bid, TODAY)
    assert [m["tender"]["source_ref"] for m in picked] == ["SYN-0001"]
    again, _ = matcher.run_for_business(con, bid, TODAY)
    assert again == []  # nothing changed, so not sent twice


def test_alert_email_both_languages(con, tenders, tmp_path):
    for t in tenders.values():
        db.upsert_tender(con, t)
    bid = _seed(con, lang="fr")
    matcher.run_for_business(con, bid, TODAY)
    paths = emailer.preview_all(con, TODAY, tmp_path)
    html = paths[0].read_text(encoding="utf-8")
    assert "Ouvrir l'avis officiel".replace("'", "&#x27;") in html
    assert "1 nouvel appel d&#x27;offres pour Test Roofing Co." in html or "Roof replacement" in html
    assert "Licence du gouvernement ouvert" in html
    assert "/u/tok" in html


def test_send_guard(monkeypatch):
    monkeypatch.setenv("TEST_EMAIL", "me@example.com")
    monkeypatch.setenv("ALLOWED_RECIPIENTS", "someone@else.com")
    monkeypatch.setenv("SENDING_ENABLED", "false")
    assert not emailer.can_send_to("me@example.com")
    monkeypatch.setenv("SENDING_ENABLED", "true")
    monkeypatch.delenv("BIDRO_PHASE5", raising=False)
    assert emailer.can_send_to("me@example.com")
    assert not emailer.can_send_to("someone@else.com")   # before phase 5, test address only
    assert not emailer.can_send_to("customer@roofer.ca")
    monkeypatch.setenv("BIDRO_PHASE5", "true")
    assert emailer.can_send_to("someone@else.com")
    assert not emailer.can_send_to("customer@roofer.ca")


# ---------- past results (phase 6) ----------
from collector import awards

AWARDS = Path(__file__).parent / "fixtures" / "canadabuys_awards_synthetic.csv"


def _awards_db(tmp_path):
    con = db.connect(tmp_path / "a.sqlite")
    results, cols = awards.parse(AWARDS.read_text(encoding="utf-8"))
    for r in results:
        awards.upsert_result(con, r)
    con.commit()
    return con, results, cols


def test_award_columns_found(tmp_path):
    _, _, cols = _awards_db(tmp_path)
    assert cols["amount"] == "contractAmount-montantContrat"
    assert cols["award_date"] == "contractAwardDate-dateAttributionContrat"
    assert cols["winner"] == "supplierLegalName-nomLegalFournisseur-eng"
    assert cols["bidders"] == "numberOfBids-nombreSoumissions"


def test_award_prices_never_guessed(tmp_path):
    _, results, _ = _awards_db(tmp_path)
    by = {r["source_ref"]: r for r in results}
    assert "AWD-0007" not in by                       # cancelled awards are left out
    assert by["AWD-0002"]["winning_price_cents"] == 45550000   # "455,500.00", currency blank = CAD
    assert by["AWD-0008"]["winning_price_cents"] is None       # two suppliers: no single price
    assert by["AWD-0009"]["winning_price_cents"] is None       # US dollars: left empty
    assert by["AWD-0001"]["trade"] == "roofing"
    assert by["AWD-0006"]["trade"] != "roofing"                 # rooftop units are HVAC


def test_past_lookup_range(tmp_path):
    con, _, _ = _awards_db(tmp_path)
    tender = {"title": "Roof replacement at the regional office", "regions": ["ON"]}
    p = awards.lookup(con, tender, "roofing", today=date(2026, 12, 18))
    assert p["n"] == 5 and p["where"] == "CA"
    assert p["lo"] < p["hi"] and p["min"] <= p["lo"] and p["hi"] <= p["max"]
    assert p["bidders"] == "5 to 8"
    assert p["won_kind"] == ("same", 3, 5)
    assert p["years"] == "2023 to 2026"


def test_past_lookup_needs_enough_results(tmp_path):
    con, _, _ = _awards_db(tmp_path)
    assert awards.lookup(con, {"title": "Painting of offices", "regions": ["ON"]}, "painting",
                         today=date(2026, 12, 18)) is None


def test_email_shows_price_range(tmp_path):
    con, _, _ = _awards_db(tmp_path)
    tender = {"title": "Roof replacement at the regional office", "regions": ["ON"], "buyer": "Test",
              "closes_at": "2027-01-15T14:00:00", "posting_url": "https://example.org", "description": ""}
    tender["past"] = awards.lookup(con, tender, "roofing", today=date(2026, 12, 18))
    out = emailer.build_alert({"business_name": "Test Roofing", "unsubscribe_token": "t"},
                              {"trades": ["roofing"], "provinces": ["ON"]},
                              [{"tender": tender, "section": "new", "action_token": "x"}], "en",
                              today=date(2026, 12, 18))
    assert "Similar jobs went for $" in out["html"]
    assert "across Canada" in out["text"] and "The same company won 3 of 5." in out["text"]


# ---------- nightly run (phase 5) ----------
import collector.__main__ as cli


def _nightly_setup(tmp_path, monkeypatch, sent):
    monkeypatch.setattr(cli, "DB_PATH", tmp_path / "n.sqlite")
    monkeypatch.setattr(cli, "DATA", tmp_path)
    monkeypatch.setattr(cli, "load_env", lambda: None)  # never pick up the real .env (Supabase, Resend) in tests
    for k in ("RESEND_API_KEY", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    for k in ("SUPABASE_URL", "SUPABASE_SERVICE_KEY", "BIDRO_PHASE5", "ALLOWED_RECIPIENTS"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("TEST_EMAIL", "me@example.com")
    monkeypatch.setenv("SENDING_ENABLED", "true")
    tender_csv = (Path(__file__).parent / "fixtures" / "canadabuys_synthetic.csv").read_text(encoding="utf-8")
    monkeypatch.setattr(canadabuys, "download", lambda url, timeout=120: AWARDS.read_text(encoding="utf-8")
                        if "award" in url.lower() else tender_csv)
    monkeypatch.setattr(cli.opendata, "READERS", {})  # Toronto and Quebec have their own tests
    monkeypatch.setattr(emailer, "resend_send", lambda to, *a, **k: sent.append(to) or {"id": "r1"})


def _mark_welcomed(day="2026-12-01"):
    """Pretend every business already got its welcome, so a run tests the regular alert."""
    con = db.connect(cli.DB_PATH)
    for (bid,) in con.execute("select id from businesses").fetchall():
        con.execute("insert into sends (business_id, kind, send_date, subject, match_count, status, sent_at, created_at) "
                    "values (?,?,?,?,?,?,?,?)", (bid, "welcome", day, "w", 0, "sent", db.now(), db.now()))
    con.commit()


def test_nightly_sends_once_to_test_address(tmp_path, monkeypatch):
    sent = []
    _nightly_setup(tmp_path, monkeypatch, sent)
    assert cli.main(["seed-test-business"]) == 0
    _mark_welcomed()
    assert cli.main(["nightly", "--date", "2026-12-14"]) == 0
    assert sent == ["me@example.com"]
    html_files = list(tmp_path.glob("previews/2026-12-14-*.html"))
    assert html_files and "Similar jobs went for" in html_files[0].read_text()
    cli.main(["nightly", "--date", "2026-12-14"])      # same day again: no second email
    assert sent == ["me@example.com"]


def test_nightly_holds_back_customers_before_phase5(tmp_path, monkeypatch):
    sent = []
    _nightly_setup(tmp_path, monkeypatch, sent)
    con = db.connect(cli.DB_PATH)
    bid = db.new_id()
    con.execute("insert into businesses (id, business_name, contact_name, email, language, unsubscribe_token, created_at) "
                "values (?,?,?,?,?,?,?)", (bid, "Real Roofer", "R", "owner@roofer.ca", "en", db.new_id(), db.now()))
    con.execute("insert into preferences (business_id, trades, provinces) values (?,?,?)",
                (bid, db.j(["roofing"]), db.j(["ON"])))
    con.commit()
    cli.main(["nightly", "--date", "2026-12-14"])
    assert sent == []


def test_supabase_push_shapes(tmp_path, monkeypatch):
    from collector import supa
    sent = []
    _nightly_setup(tmp_path, monkeypatch, sent)
    cli.main(["seed-test-business"])
    con = db.connect(cli.DB_PATH)
    cli.main(["run", "--file", str(Path(__file__).parent / "fixtures" / "canadabuys_synthetic.csv")])
    matcher.run_for_business(con, con.execute("select id from businesses").fetchone()[0], TODAY)
    calls = []

    def fake(method, path, body=None, params=None, prefer=None):
        calls.append((method, path, body, params))
        return [] if method == "GET" else None
    monkeypatch.setattr(supa, "_req", fake)
    assert supa.push_unsent_matches(con) == 1
    posts = {c[1]: c for c in calls if c[0] == "POST"}
    t = posts["tenders"][2][0]
    assert set(t) == set(supa.TENDER_COLS) and isinstance(t["unspsc_codes"], list)
    m = posts["matches"][2][0]
    assert "response" not in m and isinstance(m["reasons"], list)
    assert posts["matches"][3] == {"on_conflict": "business_id,tender_id"}


# ---------- Monday/Thursday runs delivered at 6 a.m. Eastern (2026-12-20) ----------
def test_six_am_eastern_follows_daylight_time():
    assert emailer.six_am_eastern(date(2026, 12, 21)) == "2026-12-21T11:00:00Z"   # winter, UTC-5
    assert emailer.six_am_eastern(date(2027, 7, 5)) == "2027-07-05T10:00:00Z"     # summer, UTC-4
    assert emailer.six_am_eastern(date(2027, 3, 14)) == "2027-03-14T10:00:00Z"    # 2nd Sunday of March
    assert emailer.six_am_eastern(date(2027, 11, 7)) == "2027-11-07T11:00:00Z"    # 1st Sunday of November


def test_next_run_day_is_monday_or_thursday():
    d = cli._day("next")
    assert d.weekday() in (0, 3) and 1 <= (d - date.today()).days <= 4


def test_future_run_is_scheduled_for_6am(tmp_path, monkeypatch):
    from datetime import timedelta
    calls = []
    _nightly_setup(tmp_path, monkeypatch, [])
    monkeypatch.setattr(emailer, "resend_send", lambda to, *a, **k: calls.append(k.get("scheduled_at")) or {"id": "r1"})
    cli.main(["seed-test-business"])
    _mark_welcomed()
    day = date.today() + timedelta(days=3)
    cli.main(["nightly", "--date", day.isoformat()])
    assert calls == [emailer.six_am_eastern(day)]


def test_ai_note_reads_text_block(monkeypatch):
    import io, json as _json
    from collector import notes
    seen = {}

    class R(io.BytesIO):
        def __enter__(self): return self
        def __exit__(self, *a): return False

    def fake(req, timeout=30):
        seen["body"] = _json.loads(req.data)
        return R(_json.dumps({"stop_reason": "end_turn", "content": [
            {"type": "thinking", "thinking": ""},
            {"type": "text", "text": "Check first: the site visit date.\nOur note: worth a look."}]}).encode())
    monkeypatch.setattr(notes.urllib.request, "urlopen", fake)
    check, note = notes.ai_note({"title": "Roof repair"}, "en", "k", "claude-haiku-5-5")
    assert (check, note) == ("The site visit date.", "Worth a look.")
    assert seen["body"]["thinking"] == {"type": "disabled"} and seen["body"]["model"] == "claude-haiku-5-5"


def test_note_tidy_rules():
    from collector import notes
    assert notes.tidy("whether you hold it \u2014 check") == "Whether you hold it, check"
    assert notes.tidy("delivery May\u2013June 2027") == "Delivery May-June 2027"
    assert notes.tidy("Ce appel d'offres vaut un coup d'oeil.", "fr") == "Cet appel d'offres vaut un coup d'oeil."
    assert notes.tidy("ce h\u00f4pital et ce contrat", "fr") == "Cet h\u00f4pital et ce contrat"


def test_long_note_asks_again_then_falls_back(monkeypatch):
    from collector import notes
    long_line = " ".join(["word"] * 30)
    replies = iter([(long_line, "fine"), ("short one", "short two")])
    monkeypatch.setattr(notes, "_ask", lambda *a: next(replies))
    assert notes.ai_note({"title": "x"}, "en", "k", "m") == ("Short one", "Short two")
    monkeypatch.setattr(notes, "_ask", lambda *a: (long_line, long_line))
    with __import__("pytest").raises(ValueError):
        notes.ai_note({"title": "x"}, "en", "k", "m")


def test_new_signup_gets_welcome_with_open_tenders_once(tmp_path, monkeypatch):
    got = []
    _nightly_setup(tmp_path, monkeypatch, [])
    monkeypatch.setattr(emailer, "resend_send", lambda to, subject, html_body, *a, **k:
                        got.append((to, subject, html_body, k.get("scheduled_at"))) or {"id": "r1"})
    cli.main(["seed-test-business"])
    cli.main(["run", "--file", str(Path(__file__).parent / "fixtures" / "canadabuys_synthetic.csv")])
    assert cli.main(["welcome"]) == 0
    assert len(got) == 1
    to, subject, body, when = got[0]
    assert to == "me@example.com" and subject.startswith("Welcome to Bidro") and when is None
    assert "Open now" in body or "Closing soon" in body
    assert "every Monday and Thursday" in body
    cli.main(["welcome"])                         # never twice
    assert len(got) == 1
    con = db.connect(cli.DB_PATH)
    assert con.execute("select count(*) from matches where send_id is null").fetchone()[0] == 0


def test_welcome_waits_while_address_not_allowed(tmp_path, monkeypatch):
    got = []
    _nightly_setup(tmp_path, monkeypatch, got)
    monkeypatch.setenv("SENDING_ENABLED", "false")
    cli.main(["seed-test-business"])
    cli.main(["welcome"])
    assert got == []
    con = db.connect(cli.DB_PATH)
    assert con.execute("select count(*) from sends").fetchone()[0] == 0   # tried again on a later run


def test_welcome_fr_and_no_matches_wording():
    b = {"business_name": "Toits ABC", "unsubscribe_token": "u1"}
    e = emailer.build_alert(b, {"trades": ["roofing"], "provinces": ["QC"]}, [], "fr", kind="welcome")
    assert e["subject"] == "Bienvenue chez Bidro, Toits ABC"
    assert "Aucun appel d'offres ouvert" in e["text"] and "chaque lundi et jeudi" in e["text"]


def test_cloud_does_nothing_when_nothing_is_due(tmp_path, monkeypatch):
    from collector import supa
    _nightly_setup(tmp_path, monkeypatch, [])
    monkeypatch.setenv("SUPABASE_URL", "https://example.invalid")
    monkeypatch.setenv("SUPABASE_SERVICE_KEY", "x")
    monkeypatch.setattr(supa, "alerts_ran_since", lambda iso: True)
    monkeypatch.setattr(supa, "active_businesses", lambda: [{"id": "b1", "email": "me@example.com"}])
    monkeypatch.setattr(supa, "welcomed_ids", lambda: {"b1"})
    monkeypatch.setattr(supa, "download_db", lambda path: (_ for _ in ()).throw(AssertionError("should not download")))
    assert cli.main(["cloud"]) == 0


def test_resend_request_names_bidro(monkeypatch):
    seen = {}
    class R:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self): return b'{"id": "x"}'
    def fake(req, timeout=0):
        seen["ua"] = req.get_header("User-agent")
        return R()
    monkeypatch.setenv("RESEND_API_KEY", "k")
    monkeypatch.setattr(emailer.urllib.request, "urlopen", fake)
    emailer.resend_send("a@b.c", "s", "<p>h</p>", "t", "https://bidro.ca/u/x")
    assert seen["ua"].startswith("Bidro/")


def test_email_has_referral_link_when_code_known():
    b = {"business_name": "ABC", "unsubscribe_token": "u1", "referral_code": "abc12345"}
    e = emailer.build_alert(b, {"trades": ["roofing"], "provinces": ["ON"]}, [], "en", site_url="https://bidro.ca",
                            kind="welcome")
    assert "https://bidro.ca/?ref=abc12345" in e["text"] and "bidro.ca/?ref=abc12345" in e["html"]
    f = emailer.build_alert(b, {"trades": ["roofing"], "provinces": ["QC"]}, [], "fr", site_url="https://bidro.ca",
                            kind="welcome")
    assert "https://bidro.ca/fr?ref=abc12345" in f["text"]
    none = emailer.build_alert({"business_name": "ABC", "unsubscribe_token": "u1"}, {"trades": ["roofing"], "provinces": ["ON"]},
                               [], "en", kind="welcome")
    assert "?ref=" not in none["text"]


def test_numbers_report_counts_sources_and_referrals():
    data = {"businesses": [
        {"status": "active", "created_at": "2026-12-21T10:00:00Z", "source": "google", "medium": "cpc", "campaign": "ottawa-gc",
         "referral_code": "a1", "referred_by": None},
        {"status": "active", "created_at": "2026-12-22T10:00:00Z", "source": "referral", "medium": None, "campaign": None,
         "referral_code": "b2", "referred_by": "a1"},
        {"status": "unsubscribed", "created_at": "2026-12-01T10:00:00Z", "source": None, "medium": None, "campaign": None,
         "referral_code": "c3", "referred_by": None}],
        "sends": [{"kind": "welcome", "status": "sent"}, {"kind": "alert", "status": "failed"}],
        "answers": [{"response": "wants_help"}]}
    r = cli.numbers_report(data, date(2026, 12, 23))
    assert "2026-12-21  2" in r and "google / cpc / ottawa-gc" in r and "REFERRALS: 1 sign-ups" in r
    assert "1 welcome" in r and "1 failed" in r and "1 want bid help" in r and "1 unsubscribed" in r


def test_dates_show_the_year_only_when_it_is_not_this_year():
    d, iso = date(2026, 12, 23), "2028-11-30T09:00:00-05:00"
    assert emailer.fmt_datetime(iso, "en", d) == "Thu Nov 30, 2028, 9 AM"
    assert emailer.fmt_datetime(iso, "fr", d) == "jeu. 30 nov. 2028, 9 h"
    assert emailer.fmt_datetime("2026-12-30T14:00:00-05:00", "en", d) == "Wed Dec 30, 2 PM"
    assert emailer.fmt_date("2026-12-30T14:00:00-05:00", "fr", d) == "30 déc."
    from collector import notes
    assert "(Nov 30, 2028)" in notes.plain_note({"closes_at": iso}, "en", d)[1]
    assert "(30 nov. 2028)" in notes.plain_note({"closes_at": iso}, "fr", d)[1]
