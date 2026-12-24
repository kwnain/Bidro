import sqlite3
import unittest
from datetime import date

from collector import prices


def con_with(rows):
    con = sqlite3.connect(":memory:")
    con.row_factory = sqlite3.Row
    con.execute("create table results (title, unspsc_codes, awarded_at, winner, winning_price_cents)")
    con.executemany("insert into results values (?,?,?,?,?)", rows)
    return con


class PricesTest(unittest.TestCase):
    def test_only_contracts_that_name_the_trade(self):
        t = prices.trade_for
        self.assertEqual(t("Building 20 - Roof Replacement", ["72152601"]), "roofing")
        self.assertEqual(t("Réfection de toiture, édifice 4", ["72152601"]), "roofing")
        self.assertEqual(t("Janitorial Services CFB Borden", ["76111500"]), "janitorial")
        self.assertIsNone(t("Retractable Roof Shelter", ["30241700"]))
        self.assertIsNone(t("Demolition Materials", ["12130000"]))
        self.assertIsNone(t("Equine Drug Testing Services", ["85121800"]))

    def test_titles_lose_file_numbers_only(self):
        c = prices.clean_title
        self.assertEqual(c("EV385-261739 - Contract - Roofing Membrane and Chiller Replacement"), "Roofing Membrane and Chiller Replacement")
        self.assertEqual(c("NAFC G10 Roof Replacement"), "NAFC G10 Roof Replacement")
        self.assertEqual(c("Building 48 Demolition"), "Building 48 Demolition")

    def test_build_skips_small_amended_repeated_and_people(self):
        good = [(f"Roof Replacement {i} Main St", '["72152601"]', "2026-01-10", "Acme Roofing Ltd", 10000000 + i * 100) for i in range(15)]
        extra = [good[0], ("Amend 001 - Roof Repair", '["72152601"]', "2026-01-10", None, 9000000),
                 ("Roof Repair small", '["72152601"]', "2026-01-10", None, 100),
                 ("Roof Repair old", '["72152601"]', "2015-01-10", None, 9000000),
                 ("Roof Repair Annex", '["72152601"]', "2026-02-10", "Jane Tremblay", 9000000)]
        d = prices.build(con_with(good + extra), date(2026, 12, 23))
        self.assertEqual(d["total"], 16)
        annex = next(j for j in d["trades"]["roofing"] if j[2] == "Roof Repair Annex")
        self.assertEqual(annex, [90000, "2026-02", "Roof Repair Annex", ""])


if __name__ == "__main__":
    unittest.main()


def test_email_range_leaves_out_small_jobs_and_standing_offers():
    from collector import awards
    con = sqlite3.connect(":memory:")
    con.row_factory = sqlite3.Row
    con.execute("create table results (title, unspsc_codes, awarded_at, winner, winning_price_cents, bidder_count, source_url)")
    hvac = '["72151201"]'
    con.executemany("insert into results values (?,?,?,?,?,null,'')", [
        ("HVAC Upgrades - St. Anthony Airport", hvac, "2026-04-01", "A Ltd", 141000000),
        ("Pumphouse HVAC Upgrades", hvac, "2023-11-14", "B Ltd", 15500000),
        ("HVAC System Replacement", hvac, "2025-07-06", "C Ltd", 40000000),
        ("HVAC Thermostat Upgrades", hvac, "2024-01-25", "D Ltd", 133200),
        ("HVAC Filters Standing Offer", hvac, "2026-08-19", "E Ltd", 34800000)])
    p = awards.lookup(con, {"title": "U66 HVAC Upgrades"}, "plumbing_hvac", today=date(2026, 12, 23))
    assert p["n"] == 3 and (p["lo"], p["hi"]) == (155, 1410) and p["where"] == "CA"
    assert awards.lookup(con, {"title": "U66 HVAC Upgrades"}, "av_it", today=date(2026, 12, 23)) is None


def test_contracts_without_a_code_need_a_clear_title():
    assert prices.fits("Roof Replacement, Laurier House", [], "roofing")
    assert not prices.fits("Municipal Sidewalk Tractor", [], "paving_concrete")
    assert not prices.fits("Forensic Workstation", [], "furniture")
