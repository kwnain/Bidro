"""Toronto and Quebec open data: reading, matching, and what the email says. All rows are made up."""
import json
from datetime import date

import pytest

from collector import canadabuys, db, emailer, matcher, opendata

DAY = date(2026, 12, 28)
TORONTO = {"id": "toronto_bids", "name": "Toronto", "url": "", "file_url": "t", "method": "open_data", "status": "on"}
SEAO = {"id": "seao", "name": "SEAO", "url": "", "file_url": "s", "method": "open_data", "status": "on"}


def toronto_row(**kw):
    r = {"Document Number": "111", "RFx (Solicitation) Type": "RFQ", "Issue Date": "2026-12-10",
         "NOIP (Notice of Intended Procurement) Type": "Notice of Intended Procurement",
         "Submission Deadline": "2027-01-20", "High Level Category": "Goods and Services", "Division": "Parks",
         "Solicitation Document Description": 'This Request for Quotation (the "RFQ") is an invitation by the City of '
         "Toronto to prospective suppliers to submit bids for painting works at various daycare locations."}
    r.update(kw)
    return r


def seao_release(ref="ocds-1", title="Réfection des toitures", **tender):
    t = {"title": title, "status": "active", "procurementMethod": "open", "mainProcurementCategory": "works",
         "tenderPeriod": {"startDate": "2026-12-14T00:00:00-05:00", "endDate": "2027-01-20T14:00:00-05:00"},
         "documents": [{"url": "https://seao.gouv.qc.ca/avis/1"}],
         "items": [{"description": "C01 - Bâtiments", "classification": {"id": "72000000", "description": "Construction"}}]}
    t.update(tender)
    return {"ocid": ref, "id": "2", "buyer": {"name": "Ville Exemple"}, "tender": t,
            "parties": [{"roles": ["buyer"], "name": "Ville Exemple", "address": {"locality": "Laval"}}]}


def week(*releases):
    return json.dumps({"releases": list(releases)})


@pytest.fixture
def con(tmp_path):
    c = db.connect(tmp_path / "o.sqlite")
    db.sync_sources(c, [TORONTO, SEAO])
    return c


def test_toronto_title_drops_the_legal_opening():
    t = opendata.parse_toronto(json.dumps([toronto_row()]), DAY)[0]
    assert t["title"] == "Painting works at various daycare locations"
    assert t["closes_at"] == "2027-01-20" and t["regions"] == ["ON"]


@pytest.mark.parametrize("change", [
    {"Submission Deadline": "2024-10-01"}, {"RFx (Solicitation) Type": "OTP"}, {"RFx (Solicitation) Type": "RFI"},
    {"Solicitation Document Description": "Please see Ariba event for details"},
    {"Solicitation Document Description": "Paving. Only suppliers who prequalified may bid."},
    {"Solicitation Document Description": "Arena repairs. This RFT is open only to the following firms pre-qualified under RFSQ 1"},
    {"Solicitation Document Description": "Park design. Only those Suppliers that were pre-qualified shall be considered."}])
def test_toronto_leaves_out_what_nobody_can_bid_on(change):
    assert opendata.parse_toronto(json.dumps([toronto_row(**change)]), DAY) == []


def test_toronto_job_that_leaves_the_file_closes_and_can_come_back(con, monkeypatch):
    status = lambda: con.execute("select status, last_changed_at from tenders where source_ref='111'").fetchone()
    files = {"t": json.dumps([toronto_row(), toronto_row(**{"Document Number": "222"})])}
    monkeypatch.setattr(canadabuys, "download", lambda url, timeout=0: files[url])
    opendata.collect(con, TORONTO, today=DAY)
    first = status()
    files["t"] = json.dumps([toronto_row(**{"Document Number": "222"})])
    opendata.collect(con, TORONTO, today=DAY)
    assert status()[0] == "closed"
    files["t"] = "[]"                       # an empty file is a problem on their side, not an empty city
    opendata.collect(con, TORONTO, today=DAY)
    assert con.execute("select status from tenders where source_ref='222'").fetchone()[0] == "open"
    files["t"] = json.dumps([toronto_row()])
    opendata.collect(con, TORONTO, today=DAY)
    assert tuple(status()) == ("open", first[1])   # back, and not announced as a change


def test_seao_reads_open_calls_only():
    got = opendata.parse_seao(week(seao_release(), seao_release("ocds-2", procurementMethod="selective"),
                                   seao_release("ocds-3", status="cancelled")))
    assert [(t["source_ref"], t["status"]) for t in got] == [("ocds-1", "open"), ("ocds-3", "cancelled")]
    assert got[0]["closes_at"] == "2027-01-20T14:00:00-05:00" and got[0]["city"] == "Laval" and got[0]["language"] == "fr"


def test_seao_reads_each_week_once_and_follows_changes(con, monkeypatch):
    asked = []
    names = ["hebdo_20261207_20261213.json", "hebdo_20261214_20261220.json"]
    files = {names[0]: week(seao_release(), seao_release("old", tenderPeriod={"endDate": "2026-12-12T10:00:00-05:00"})),
             names[1]: week(seao_release(status="cancelled"))}

    def download(url, timeout=0):
        asked.append(url)
        if url == "s":
            return json.dumps({"result": {"resources": [{"name": n, "url": n, "format": "JSON"} for n in names]}})
        return files[url]
    monkeypatch.setattr(canadabuys, "download", download)
    opendata.collect(con, SEAO, today=DAY)
    assert [tuple(r) for r in con.execute("select source_ref, status from tenders")] == [("ocds-1", "cancelled")]
    opendata.collect(con, SEAO, today=DAY)
    assert asked == ["s", *names, "s"]


@pytest.mark.parametrize("title,trade,fits", [
    ("Réfection des toitures", "roofing", True), ("Déneigement des toitures", "roofing", False),
    ("Services professionnels en ingénierie, réfection des toitures", "roofing", False),
    ("Services professionnels en ingénierie, réfection des toitures", "engineering_consulting", True),
    ("Balayage et nettoyage de chaussées", "janitorial", False), ("Entretien ménager de l’aérogare", "janitorial", True)])
def test_title_decides_the_trade(title, trade, fits):
    t = opendata.parse_seao(week(seao_release(title=title, mainProcurementCategory="services")))[0]
    assert (matcher.score_for_trade(t, matcher.load_trades()[trade])[0] >= matcher.SEND_LINE) == fits


def test_every_trade_has_open_data_words():
    assert all((t.get("open_data") or {}).get("words") for t in matcher.load_trades().values())


def test_switched_off_source_is_never_matched(con):
    db.upsert_tender(con, opendata.parse_seao(week(seao_release()))[0])
    assert matcher.open_counts(con, DAY)["total"] == 1
    db.sync_sources(con, [{**SEAO, "status": "off"}])
    assert matcher.open_counts(con, DAY)["total"] == 0


def test_email_credits_only_the_sources_it_uses():
    b = {"business_name": "Peintres ABC", "unsubscribe_token": "u"}
    match = lambda t: {"tender": t, "section": "new", "action_token": "a", "score": 55}
    tor = opendata.parse_toronto(json.dumps([toronto_row()]), DAY)[0]
    qc = opendata.parse_seao(week(seao_release()))[0]
    e = emailer.build_alert(b, {"trades": ["painting"]}, [match(tor)], "en", today=DAY)
    assert "Wed Jan 20, 2027" in e["text"] and "AM" not in e["text"].split("BIDRO")[0].split("Wed Jan 20, 2027")[1][:6]
    for body in (e["text"], e["html"]):
        assert "Licence - Toronto" in body and "CC BY" not in body and "search for 111" in body
    e = emailer.build_alert(b, {"trades": ["roofing"]}, [match(qc)], "en", today=DAY)
    assert "CC BY 4.0" in e["html"] and "Licence - Toronto" not in e["html"] and "Posting in French" in e["html"]
    e = emailer.build_alert(b, {"trades": ["roofing"]}, [match(qc)], "fr", today=DAY)
    assert "CC BY 4.0" in e["text"] and "Avis en anglais" not in e["text"]


def test_note_never_claims_what_these_sources_do_not_say():
    from collector import notes
    qc = opendata.parse_seao(week(seao_release()))[0]
    assert "addenda_count" not in notes._prompt(qc, "en") and "Never say" in notes._prompt(qc, "en")
    assert "addenda_count" in notes._prompt({"source_id": "canadabuys_tenders", "title": "Roof"}, "en")
