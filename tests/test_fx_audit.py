import sys
import unittest
import tempfile
import sqlite3
from pathlib import Path
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import fx_audit as fx


def sample(q, r, m):
    return fx.audit(pd.DataFrame(dict(lcu_fx_rate=q, inter_lcu_bank_fx=r, fx_margin=m)))


class AuditTests(unittest.TestCase):
    def test_rate_checks(self):
        x = sample([9, 9, None, 8], [10, 0, 10, 10], [10, 10, 10, 5])
        self.assertEqual(x.valid.tolist(), [True, False, False, False])

    def test_quote_only(self):
        a, b = fx.effects(sample([9], [10], [10]), sample([8], [10], [20]))
        self.assertAlmostEqual(a, 10)
        self.assertAlmostEqual(b, 0)

    def test_benchmark_only(self):
        a, b = fx.effects(sample([9], [10], [10]), sample([9], [12], [25]))
        self.assertAlmostEqual(a, 0)
        self.assertAlmostEqual(b, 15)

    def test_multiple_quotes(self):
        a = sample([9, 8], [10, 8], [10, 0])
        b = sample([7], [10], [30])
        self.assertAlmostEqual(sum(fx.effects(a, b)), 25)

    def test_scenarios(self):
        self.assertEqual(fx.sensitivity(10, 0), 0)
        self.assertAlmostEqual(fx.sensitivity(10, -10), -10)
        with self.assertRaises(ValueError):
            fx.sensitivity(10, -100)

    def test_pipeline(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "sql_results").mkdir()
            db = sqlite3.connect(folder / "sql_results/pricing.sqlite")
            try:
                for filename in ["01_schema.sql", "02_analysis.sql"]:
                    db.executescript((fx.ROOT / "sql" / filename).read_text(encoding="utf-8-sig"))
                rows = []
                for i, (firm, margin) in enumerate([("A", 10), ("B", 20), ("C", 30)]):
                    for j, quarter in enumerate([fx.Q2, fx.Q3]):
                        m = j * margin
                        row = dict(source_sheet="s", excel_row=2*i+j+2, amount_band="cc1",
                                   source_code="MYS", destination_code="BGD", quarter=quarter,
                                   firm=firm, lcu_code="MYR", lcu_amount=610, lcu_fee=0,
                                   fx_margin=m, total_cost_pct=m, payment_instrument="bank",
                                   access_point="app", pickup_method="cash", speed_actual="fast")
                        rows.append(dict(**row, lcu_fx_rate=100-m if i != 2 else None,
                                         inter_lcu_bank_fx=100))
                        db.execute("INSERT INTO quotes (" + ",".join(row) + ") VALUES (" +
                                   ",".join(["?"]*len(row)) + ")", list(row.values()))
                db.commit()
            finally:
                db.close()
            pd.DataFrame(rows).to_csv(folder / "quotes_clean.csv", index=False)
            pairs, x = fx.load(folder)
            s, scenarios, providers = fx.summarize(pairs, fx.audit(x))
            self.assertEqual(s.verified_pairs.iloc[0], 2)
            self.assertEqual(s.equivalent_rm.iloc[0], 122)
            self.assertEqual(s.loo_min_pp.iloc[0], 15)
            self.assertEqual(s.loo_max_pp.iloc[0], 25)
            self.assertAlmostEqual(s.quote_pp.iloc[0], 15)
            self.assertEqual(scenarios.change_pp.iloc[3], 20)


if __name__ == "__main__":
    unittest.main()
