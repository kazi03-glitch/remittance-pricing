"""Run python tests/test_results.py after python src/build_database.py.
Uses only standard Python. The database and CSVs are opened read-only.
"""
from collections import defaultdict
from contextlib import closing
from pathlib import Path
from statistics import mean, median
import csv
import math
import sqlite3
import unittest

FOLDER = Path(__file__).resolve().parents[1] / "data" / "processed" / "sql_results"
KEY = ("destination_code", "amount_band", "lcu_amount")
ATTR = ("payment_instrument", "access_point", "pickup_method", "speed_actual")


def sign_test(changes):
    """Exact two-sided sign test, conditional on nonzero provider changes."""
    up = sum(d > 0 for d in changes)
    down = sum(d < 0 for d in changes)
    n = up + down
    if not n:
        return up, down, None
    tail = sum(math.comb(n, k) for k in range(min(up, down) + 1))
    return up, down, min(1.0, 2 * tail / (2 ** n))


def paired_changes(rows):
    # Match the same firm and service across quarters, averaging repeated offers.
    groups = defaultdict(lambda: defaultdict(list))
    for r in rows:
        key = tuple(r[k] for k in KEY + ("provider",) + ATTR)
        if r["quarter"] in ("2022-Q2","2022-Q3") and None not in key:
            groups[key][r["quarter"]].append(
                (r["total_cost_pct"], r["fx_margin"], 100*r["lcu_fee"]/r["lcu_amount"]))
    pairs = defaultdict(list)
    for key, quarters in groups.items():
        if len(quarters) == 2:
            q2, q3 = quarters["2022-Q2"], quarters["2022-Q3"]
            change = tuple(mean(x[i] for x in q3) - mean(x[i] for x in q2) for i in range(3))
            pairs[key[:3]].append((key[3], *change))
    return pairs


class ResultChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db = FOLDER / "pricing.sqlite"
        if not db.is_file():
            raise FileNotFoundError("Run python src/build_database.py first. Missing " + str(db))
        with closing(sqlite3.connect(db.as_uri()+"?mode=ro", uri=True)) as con:
            con.row_factory = sqlite3.Row
            cls.rows = list(con.execute("""SELECT *, lower(trim(firm)) AS provider,
                round(lcu_amount*total_cost_pct/100.0,2) AS cost_rm
                FROM quotes WHERE review_reason IS NULL"""))
        cls.pairs = paired_changes(cls.rows)

    def read_table(self, name, keys):
        result = {}
        with (FOLDER / name).open(encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            self.assertTrue(set(keys).issubset(reader.fieldnames or []), name)
            for row in reader:
                key = tuple(float(row[k]) if k=="lcu_amount" else row[k] for k in keys)
                self.assertNotIn(key, result, f"Duplicate in {name}")
                result[key] = row
        return result

    def test_01_original_snapshot(self):
        # Expected counts for the user's December 2026 run. Review after a data refresh.
        counts = {d:sum(r["destination_code"] == d for r in self.rows) for d in ("BGD","IDN")}
        self.assertEqual(counts, {"BGD":2435, "IDN":2659}, "Has the workbook or cleaning policy changed?")

    def test_02_fee_summary(self):
        table = self.read_table("fee_summary.csv", ("destination_code",))
        self.assertEqual(set(table), {(r["destination_code"],) for r in self.rows})
        groups = defaultdict(list)
        for r in self.rows:
            key = tuple(r[k] for k in KEY + ("quarter",) + ATTR)
            if None not in key:
                groups[key].append(r)
        for (country,), row in table.items():
            eligible = matched = reversals = 0
            for key, offers in groups.items():
                if key[0] != country or len({x["provider"] for x in offers}) < 2:
                    continue
                eligible += 1
                matched += len(offers)
                fee = min(x["lcu_fee"] for x in offers)
                best_tied = min(x["cost_rm"] for x in offers if x["lcu_fee"] == fee)
                reversals += best_tied > min(x["cost_rm"] for x in offers)
            expected = (sum(r["destination_code"] == country for r in self.rows), matched, eligible, reversals)
            self.assertEqual(tuple(int(row[k]) for k in ("clean_rows","matched_rows","eligible_groups","reversals")), expected, country)
            if eligible:
                self.assertAlmostEqual(float(row["reversal_pct"]),100*reversals/eligible,delta=.005001)
            else:
                self.assertEqual(row["reversal_pct"], "")
            print(f"{country}: {reversals} reversals in {eligible} comparable groups ({matched} quotes).")

    def test_03_change_summary(self):
        table = self.read_table("change_summary.csv", KEY)
        self.assertEqual(set(table), set(self.pairs))
        for key, rows in self.pairs.items():
            row = table[key]
            self.assertEqual(int(row["service_pairs"]),len(rows))
            self.assertEqual(int(row["providers"]),len({p[0] for p in rows}))
            for i, metric in enumerate(("cost","fx","fee"),1):
                # SQL rounds service changes to 5 decimals and group means to 3.
                self.assertAlmostEqual(float(row[f"avg_{metric}_change_pp"]),
                                       mean(p[i] for p in rows), delta=.000506, msg=str((key,metric)))


def report(pairs):
    print("\nExploratory Q3 minus Q2 2022 changes, one average per matched provider.")
    print("Two-sided sign test. Ties excluded. Holm correction across reported groups.")
    tests = []
    for key, rows in sorted(pairs.items()):
        firms = defaultdict(list)
        for provider, cost, fx, fee in rows:
            firms[provider].append(cost)
        changes = [round(mean(values),5) for values in firms.values()]
        up, down, p = sign_test(changes)
        print(f"{key[0]} RM{key[2]:g} ({key[1]}): {up} up, {down} down, "
              f"{len(changes)-up-down} tied. Median change {median(changes):+.3f} pp.")
        if p is not None:
            tests.append((p,key))
        else:
            print("No nonzero provider changes. Test unavailable.")
    if not pairs:
        print("No matched services. No statistical conclusion is possible.")
    adjusted = 0.0
    for i,(p,key) in enumerate(sorted(tests)):
        adjusted = max(adjusted,min(1.,p*(len(tests)-i)))
        print(f"{key[0]} RM{key[2]:g} ({key[1]}): p={p:.5g}, Holm-adjusted p={adjusted:.5g}")
    print("Provider signs may share market shocks. Treat tests as exploratory, not causal.")


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(ResultChecks)
    status = unittest.TextTestRunner(verbosity=2).run(suite)
    if not status.wasSuccessful():
        raise SystemExit(1)
    report(ResultChecks.pairs)
