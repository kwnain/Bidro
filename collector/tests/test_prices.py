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
