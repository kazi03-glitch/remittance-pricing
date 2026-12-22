"""Validate, then reshape the two amount bands. Never edit the source workbook."""
import pandas as pd
import numpy as np
from config import PROCESSED_DATA_DIR
from data_validation import FIELDS, validate


def reshape(df):
    common = df.loc[:, ~df.columns.str.startswith(("cc1_", "cc2_"))].copy()
    # Keep product, payment instrument and access point distinct across survey designs.
    common = common.rename(columns={"pick_up_method": "legacy_pickup_method"})
    parts = []
    for band in ("cc1", "cc2"):
        block = common.copy()
        block["amount_band"] = band
        for field in FIELDS:
            block[field] = df[f"{band}_{field}"]
        parts.append(block)
    out = pd.concat(parts, ignore_index=True)
    out["review_reason"] = ""

    def flag(mask, reason):
        out.loc[mask.fillna(False), "review_reason"] += reason + "|"

    flag(out["id"].isna(), "missing_id")
    flag(out["firm"].isna(), "missing_firm")
    flag(out["repeated_id_period"], "check_repeated_id")
    quarters = out["period"].astype("string").str.extract(r"^(\d{4})_([1-4])Q$")
    out["quarter"] = quarters[0] + "-Q" + quarters[1]
    flag(out["quarter"].isna(), "check_period")
    out["lcu_code"] = out["lcu_code"].astype("string").str.upper()
    flag(out.lcu_code.fillna("") != "MYR", "check_currency")

    for field in ("lcu_amount", "lcu_fee", "lcu_fx_rate", "fx_margin", "total_cost_pct"):
        raw = out[field]
        out[field + "_original"] = raw
        number = pd.to_numeric(raw, errors="coerce").astype(float)
        out[field] = number.where(np.isfinite(number))
        flag(raw.notna() & out[field].isna(), "invalid_" + field)
    flag(out.lcu_amount.isna() | (out.lcu_amount <= 0), "check_amount")
    flag(out.lcu_fee.isna() | (out.lcu_fee < 0), "check_fee")
    flag(out.fx_margin.isna(), "missing_margin")
    flag(out.total_cost_pct.isna(), "missing_total")
    flag(out.lcu_fx_rate <= 0, "check_fx_rate")
    if "transparent" in out:
        flag(out["transparent"].astype("string").str.lower().isin(
            ["no", "n", "false", "0", "0.0"]), "check_transparency")
    # Treat cost and margin as percentage points. Flag inconsistencies, never rescale silently.
    out["fee_pct"] = 100 * out.lcu_fee / out.lcu_amount.where(out.lcu_amount > 0)
    out["cost_gap_pp"] = out.total_cost_pct - (out.fee_pct + out.fx_margin)
    flag(out.cost_gap_pp.abs() > 0.10, "check_cost_units_or_rounding")
    out["review_reason"] = out.review_reason.str.rstrip("|")
    if len(out) != len(df) * 2 or out.duplicated(["source_sheet","excel_row","amount_band"]).any():
        raise ValueError("Source rows and amount bands do not reconcile")
    return out


def main():
    data = reshape(validate())
    needs_review = data.review_reason.ne("")
    folder = PROCESSED_DATA_DIR
    for name, frame in [("quotes_clean", data.loc[~needs_review]),
                        ("quotes_review", data.loc[needs_review])]:
        frame.to_csv(folder / (name + ".csv"), index=False, encoding="utf-8-sig")
        print(name, len(frame))
    summary = data.assign(review=needs_review).groupby(
        ["source_sheet", "destination_code", "amount_band"]).agg(
        amount_rows=("review", "size"), review_rows=("review", "sum"))
    summary["clean_rows"] = summary.amount_rows - summary.review_rows
    summary.to_csv(folder / "coverage.csv")
    print(summary.to_string())
    print("Most common review flags:")
    print(data.loc[needs_review, "review_reason"].str.split("|", regex=False)
          .explode().value_counts().head(10).to_string())
    print("Saved results in", folder)
    if needs_review.all():
        print("WARNING: Review all rows before analysis. Check units and country codes.")


if __name__ == "__main__":
    main()
