"""Phase 5. Run python src/exploratory_analysis.py from the project root."""
from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
from config import PROCESSED_DATA_DIR

SOURCE = "The World Bank, Remittance Prices Worldwide, available at http://remittanceprices.worldbank.org"
LABELS = {"BGD": "Bangladesh", "IDN": "Indonesia"}


def load_and_check(folder):
    frames = []
    for status in ("clean", "review"):
        data = pd.read_csv(folder / f"quotes_{status}.csv", low_memory=False,
                           keep_default_na=False, na_values=[""])
        if data.review_reason.notna().ne(status == "review").any():
            raise ValueError(f"Unexpected review flags in quotes_{status}.csv")
        frames.append(data.assign(flagged=status == "review"))
    quotes = pd.concat(frames, ignore_index=True)
    key = ["source_sheet", "excel_row"]
    if quotes.empty or not quotes.source_code.eq("MYS").all() or not quotes.destination_code.isin(LABELS).all():
        raise ValueError("Check corridor selection in Phase 4.")
    if (quotes[key].isna().any().any() or not quotes.amount_band.isin(["cc1", "cc2"]).all()
            or quotes.duplicated(key + ["amount_band"]).any()
            or not quotes.groupby(key).size().eq(2).all()
            or not quotes.groupby(key).destination_code.nunique().eq(1).all()):
        raise ValueError("Expected one cc1 and one cc2 per source record.")
    audit = pd.read_csv(folder / "sheet_audit.csv").set_index("sheet")
    counts = quotes.drop_duplicates(key).groupby(["source_sheet", "destination_code"]).size()
    expected = {(sheet, code): int(row["MYS_" + code]) for sheet, row in audit.iterrows()
                for code in LABELS if row["MYS_" + code] > 0}
    if counts.to_dict() != expected:
        raise ValueError("Source counts disagree with sheet_audit.csv. Rerun Phase 4.")
    return quotes


def main(folder=PROCESSED_DATA_DIR):
    folder = Path(folder)
    quotes = load_and_check(folder)
    clean = quotes.loc[~quotes.flagged].copy()
    if clean.empty:
        raise ValueError("No clean records. Inspect the Phase 4 flags first.")
    output = folder / "eda"
    output.mkdir(exist_ok=True)
    coverage = quotes.groupby(["source_sheet", "destination_code", "amount_band"]).agg(
        observations=("flagged", "size"), flagged=("flagged", "sum"))
    coverage["retained"] = coverage.observations - coverage.flagged
    coverage["flagged_pct"] = 100 * coverage.flagged / coverage.observations
    coverage.to_csv(output / "coverage_by_period.csv", float_format="%.4f")
    combos = quotes.loc[quotes.flagged].groupby(["destination_code", "review_reason"]).size()
    combos.to_csv(output / "flag_combinations.csv", header=["rows"])

    # Every retained quote has equal weight. Keep the actual MYR principal separate.
    keys = ["destination_code", "amount_band", "lcu_amount", "quarter"]
    stats = clean.groupby(keys).agg(
        observations=("total_cost_pct", "size"), providers=("firm", "nunique"),
        median_cost_pct=("total_cost_pct", "median"), mean_cost_pct=("total_cost_pct", "mean"),
        median_fee_pct=("fee_pct", "median"), median_fx_pct=("fx_margin", "median"),
        p25_pct=("total_cost_pct", lambda x: x.quantile(.25)),
        p75_pct=("total_cost_pct", lambda x: x.quantile(.75))).reset_index()
    if stats.observations.sum() != len(clean):
        raise ValueError("Missing grouping fields. Inspect the clean CSV.")
    stats.to_csv(output / "quarterly_costs.csv", index=False, float_format="%.5f")
    print("Amount rows:", len(quotes), "| Retained:", len(clean), "| Flagged:", len(quotes)-len(clean))
    print(coverage.round(2).to_string())
    print("\nReview combinations by destination")
    print(combos.to_string())
    print("\nLatest quarter for each destination and amount band (all observed principals)")
    last = stats.groupby(keys[:2]).quarter.transform("max")
    print(stats.loc[stats.quarter.eq(last)].round(3).to_string(index=False))

    # Explicit gaps avoid drawing a trend through an unobserved quarter.
    clean["date"] = pd.PeriodIndex(clean.quarter.str.replace("-", "", regex=False),
                                    freq="Q").to_timestamp()
    calendar = pd.date_range(clean.date.min(), clean.date.max(), freq="QS")
    fig, axes = plt.subplots(2, 2, figsize=(13, 7.5), sharex=True, sharey=True)
    for i, (code, name) in enumerate(LABELS.items()):
        for j, band in enumerate(["cc1", "cc2"]):
            ax = axes[i, j]
            group = clean[(clean.destination_code == code) & (clean.amount_band == band)]
            for n, (amount, rows) in enumerate(group.groupby("lcu_amount")):
                values = rows.groupby("date").total_cost_pct.median().reindex(calendar)
                ax.plot(calendar, values, marker=".", lw=1.6, label=f"RM {amount:,.2f}",
                        color=["#006D77","#BC5224","#345995","#734786"][n % 4])
            if not group.empty:
                ax.legend(fontsize=8, frameon=False, ncol=2)
            else:
                ax.text(.5,.5,"No retained quotes",transform=ax.transAxes,ha="center")
            ax.set_title(f"Malaysia to {name}  /  {band.upper()}", loc="left", fontsize=11)
            ax.yaxis.set_major_formatter(PercentFormatter(100, decimals=1))
            ax.grid(axis="y", alpha=.2)
            ax.spines[["top", "right"]].set_visible(False)
    fig.suptitle("Median quoted transfer cost by quarter", fontsize=17, x=.06, ha="left")
    fig.text(.06,.07,"Each retained quote has equal weight. Changes in provider and service mix can affect the median.",fontsize=10)
    fig.text(.06,.035,SOURCE,fontsize=8)
    fig.tight_layout(rect=(.02,.1,.99,.94))
    fig.savefig(output / "quarterly_costs.png", dpi=180)
    plt.close(fig)
    print("\nSaved 3 CSV tables and quarterly_costs.png in", output)


if __name__ == "__main__":
    main()
