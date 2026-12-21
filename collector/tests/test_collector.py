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
    assert p["n"] == 5 and p["where"] == "ON"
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
    assert "in Ontario" in out["text"] and "The same company won 3 of 5." in out["text"]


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
    monkeypatch.setattr(emailer, "resend_send", lambda to, *a, **k: sent.append(to) or {"id": "r1"})


def test_nightly_sends_once_to_test_address(tmp_path, monkeypatch):
    sent = []
    _nightly_setup(tmp_path, monkeypatch, sent)
    assert cli.main(["seed-test-business"]) == 0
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
