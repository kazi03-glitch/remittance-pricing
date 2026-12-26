import unittest
import sys
from pathlib import Path
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from macro_analysis import compare, KEY, METRICS, QUARTERS


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        keys = [(d, b, a) for d in ["BGD", "IDN"]
                for b, a in [("cc1", 610), ("cc2", 1530)]]
        self.q = pd.DataFrame([(*key, q, v) for key in keys
                               for q, v in zip(QUARTERS, [2, 14, 8])],
                              columns=KEY + ["quarter", "median_cost_pct"])
        self.m = pd.DataFrame([(*k, v, v-.1, .1) for k, v in zip(keys, [11, 10, 1, 2])],
                              columns=KEY + METRICS)

    def test_direction_and_alignment(self):
        med, gaps = compare(self.q, self.m.iloc[::-1])
        self.assertEqual(list(gaps.iloc[:, 0]), [10, 8])
        self.assertTrue((med.q4_minus_q2_pp == 6).all())

    def test_missing_quarter(self):
        with self.assertRaises(ValueError):
            compare(self.q.iloc[1:], self.m)

    def test_duplicate(self):
        with self.assertRaises(ValueError):
            compare(pd.concat([self.q, self.q]), self.m)

    def test_components(self):
        self.m.loc[0, METRICS[1]] = 0
        with self.assertRaises(ValueError):
            compare(self.q, self.m)


if __name__ == "__main__":
    unittest.main()
