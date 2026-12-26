"""Phase 9. Read the Phase 6 match set and audit it against Phase 4 rates."""
from pathlib import Path
from contextlib import closing
import sqlite3
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/processed"
GROUP = ["destination_code", "amount_band", "lcu_amount"]
SERVICE = GROUP + ["provider", "payment_instrument", "access_point", "pickup_method", "speed_actual"]
ROW = ["source_sheet", "excel_row", "amount_band"]
TOL = 0.10
Q2, Q3 = "2022-Q2", "2022-Q3"


def load(folder):
    path = (folder / "sql_results/pricing.sqlite").resolve()
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        pairs = pd.read_sql_query("SELECT * FROM matched_2022", db)
        quotes = pd.read_sql_query("""
            SELECT *, lower(trim(firm)) AS provider FROM clean_quotes
            WHERE quarter IN ('2022-Q2','2022-Q3')""", db)
    fields = ROW + ["lcu_fx_rate", "inter_lcu_bank_fx", "fx_margin", "quarter", "destination_code"]
    raw = pd.read_csv(folder / "quotes_clean.csv", usecols=fields, low_memory=False)
    x = quotes.merge(pairs[SERVICE], on=SERVICE, validate="many_to_one")
    x = x.merge(raw, on=ROW, how="left", validate="one_to_one", suffixes=("", "_csv"))
    if (x.empty or not x.quarter.eq(x.quarter_csv).all()
            or not x.destination_code.eq(x.destination_code_csv).all()
            or not np.allclose(x.fx_margin, x.fx_margin_csv)):
        raise ValueError("CSV and database disagree. Rebuild the Phase 6 database.")
    return pairs, x


def audit(x):
    x = x.copy()
    for col in ["lcu_fx_rate", "inter_lcu_bank_fx"]:
        a = pd.to_numeric(x[col], errors="coerce")
        x[col] = a.where(np.isfinite(a) & (a > 0))
    x["computed_pp"] = 100 * (1 - x.lcu_fx_rate / x.inter_lcu_bank_fx)
    x["gap_pp"] = x.computed_pp - x.fx_margin
    x["valid"] = x.gap_pp.abs().le(TOL)
    return x


def effects(a, b):
    # Average over every Q2 x Q3 combination within a service.
    # Split the interaction equally between the two possible update orders.
    def margin(q, r):
        return 100 * (1 - q / r)
    base, end = a.computed_pp.mean(), b.computed_pp.mean()
    quote_first = margin(b.lcu_fx_rate.mean(), (1 / a.inter_lcu_bank_fx).mean() ** -1)
    ref_first = margin(a.lcu_fx_rate.mean(), (1 / b.inter_lcu_bank_fx).mean() ** -1)
    quote = ((quote_first - base) + (end - ref_first)) / 2
    return quote, end - base - quote


def sensitivity(q3_margin, shift_pct):
    if shift_pct <= -100:
        raise ValueError("Benchmark must stay positive")
    return (100 - q3_margin) * shift_pct / (100 + shift_pct)


def summarize(pairs, x):
    if pairs.duplicated(SERVICE).any():
        raise ValueError("Duplicate matched service")
    lookup = dict(iter(x.groupby(SERVICE, sort=False)))
    records = []
    for row in pairs.to_dict("records"):
        block = lookup[tuple(row[k] for k in SERVICE)]
        a, b = [block[block.quarter == q] for q in (Q2, Q3)]
        if a.empty or b.empty:
            raise ValueError("Incomplete match")
        row["verified"] = bool(block.valid.all())
        row["q3_margin"] = b.fx_margin.mean()
        row["quote_pp"], row["benchmark_pp"] = (
            effects(a, b) if row["verified"] else (np.nan, np.nan))
        records.append(row)
    details = pd.DataFrame(records)
    results, scenarios, providers = [], [], []
    for key, g in details.groupby(GROUP):
        ids = dict(zip(GROUP, key))
        amount = key[-1]
        p = g.groupby("provider").cost_change_pp.mean()
        v = g[g.verified]
        mean = g.cost_change_pp.mean()
        loo = (p.sum() - p) / (len(p) - 1) if len(p) > 1 else pd.Series(dtype=float)
        for name, val in p.items():
            providers.append(dict(**ids, provider=name, change_pp=val,
                                  without_provider_pp=loo.get(name, np.nan)))
        results.append(dict(**ids, pairs=len(g), verified_pairs=len(v),
            mean_pp=mean, equivalent_rm=mean*amount/100,
            provider_mean_pp=p.mean(), provider_median_pp=p.median(),
            loo_min_pp=loo.min(), loo_max_pp=loo.max(),
            verified_fx_pp=v.fx_change_pp.mean(), quote_pp=v.quote_pp.mean(),
            benchmark_pp=v.benchmark_pp.mean(),
            residual_pp=(v.fx_change_pp-v.quote_pp-v.benchmark_pp).mean()))
        for shift in [-10, -5, -2, 0, 2, 5, 10]:
            change = (g.cost_change_pp + sensitivity(g.q3_margin, shift)).mean()
            scenarios.append(dict(**ids, q3_reference_shift_pct=shift,
                                  change_pp=change, equivalent_rm=change*amount/100))
    return tuple(map(pd.DataFrame, [results, scenarios, providers]))


def main(folder=DATA):
    pairs, x = load(folder)
    x = audit(x)
    summary, scenarios, providers = summarize(pairs, x)
    out = folder / "fx_audit"
    out.mkdir(exist_ok=True)
    for name, frame in [("summary", summary), ("scenarios", scenarios),
                        ("providers", providers), ("rate_checks", x[ROW + [
                        "destination_code", "quarter", "provider", "lcu_fx_rate",
                        "inter_lcu_bank_fx", "fx_margin", "computed_pp", "gap_pp", "valid"]])]:
        frame.to_csv(out / (name + ".csv"), index=False, float_format="%.6f")
    print(summary.round(4).to_string(index=False))
    print(f"Rate checks passed: {x.valid.sum()} of {len(x)} matched quote rows.")
    if not x.valid.all():
        print("Review rate_checks.csv before interpreting the decomposition.")
    print("Reports saved in", out)


if __name__ == "__main__":
    main()
