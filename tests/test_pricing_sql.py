import sqlite3
import unittest
from pathlib import Path


class PricingTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        for name in ["01_schema.sql", "02_analysis.sql"]:
            self.db.executescript((Path(__file__).resolve().parents[1] / "sql" / name).read_text(encoding="utf-8"))

    def quote(self, number, firm, fee, total, speed="instant", reason=None):
        self.db.execute("""INSERT INTO quotes VALUES
          ('example',?,'cc1','MYS','BGD','2025-Q1',?,'MTO','MYR',100,?,?,?,
           'cash','agent','bank',?,?)""", (number,firm,fee,total-fee,total,speed,reason))

    def result(self):
        return self.db.execute("SELECT eligible_groups,reversals,reversal_pct FROM fee_summary").fetchone()

    def test_reversal(self):
        self.quote(1,"A",1,5)
        self.quote(2,"B",2,4)
        self.assertEqual(self.result(), (1,1,100))

    def test_tie(self):
        self.quote(1,"A",1,5)
        self.quote(2,"B",1,3)
        self.quote(3,"C",2,4)
        self.assertEqual(self.result(), (1,0,0))

    def test_exclusions(self):
        self.quote(1,"A",1,5)
        self.quote(2,"A",2,4)
        self.quote(3,"B",2,4,"tomorrow")
        self.quote(4,"C",2,4,reason="check_fee")
        self.quote(5,"D",2,4,None)
        self.assertEqual(self.result(), (0,0,None))

    def test_duplicate(self):
        self.quote(1,"A",1,5)
        with self.assertRaises(sqlite3.IntegrityError):
            self.quote(1,"A",1,5)


    def test_same_service_over_time(self):
        self.quote(1,"A",1,5)
        self.quote(2,"A",1,8)
        self.quote(3,"B",1,10)
        self.db.execute("UPDATE quotes SET quarter=CASE WHEN excel_row=1 THEN '2022-Q2' ELSE '2022-Q3' END")
        row = self.db.execute("SELECT service_pairs, avg_cost_change_pp, avg_fx_change_pp, avg_fee_change_pp FROM change_summary").fetchone()
        self.assertEqual(row, (1,3,3,0))


if __name__ == "__main__":
    unittest.main()
