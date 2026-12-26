"""Compare matched services and quarterly medians for two Malaysian corridors."""
from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

ROOT = Path(__file__).resolve().parents[1]
KEY = ["destination_code", "amount_band", "lcu_amount"]
QUARTERS = ["2022-Q2", "2022-Q3", "2022-Q4"]
METRICS = ["avg_cost_change_pp", "avg_fx_change_pp", "avg_fee_change_pp"]


def compare(q, matched):
    index = pd.MultiIndex.from_tuples(
        [(d, b, a) for d in ["BGD", "IDN"] for b, a in [("cc1", 610), ("cc2", 1530)]],
        names=KEY)
    m = matched.set_index(KEY)

    if not m.index.is_unique:
        raise ValueError("Duplicate matched service summary records detected")

    m = m.reindex(index)
    med = q[q.quarter.isin(QUARTERS)].pivot(
        index=KEY, columns="quarter", values="median_cost_pct"
    ).reindex(index=index, columns=QUARTERS)
    if m[METRICS].isna().any().any() or med.isna().any().any():
        raise ValueError("Missing expected corridor, amount, quarter or metric")
    residual = m[METRICS[0]] - m[METRICS[1]] - m[METRICS[2]]
    if (residual.abs() > 0.002).any():
        raise ValueError("Cost change does not reconcile with FX and fee changes")
    med["q3_minus_q2_pp"] = med["2022-Q3"] - med["2022-Q2"]
    med["q4_minus_q2_pp"] = med["2022-Q4"] - med["2022-Q2"]
    gaps = m.loc["BGD", METRICS] - m.loc["IDN", METRICS]
    return med, gaps.add_prefix("bgd_minus_idn_")


def plot(med, path):
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.8), sharey=True)
    for ax, band, amount in zip(axes, ["cc1", "cc2"], [610, 1530]):
        for code, label, color in [("BGD", "Bangladesh", "#006C70"),
                                   ("IDN", "Indonesia", "#A34716")]:
            values = med.loc[(code, band, amount), QUARTERS].astype(float)
            ax.plot(range(3), values, "o-", lw=2.6, color=color, label=label)
            for x, y in enumerate(values):
                ax.text(x, y + (-1.15 if code == "BGD" and x == 0 else .65), f"{y:.3f}".rstrip("0").rstrip(".") + "%", ha="center", color=color)
        ax.set(xticks=range(3), xticklabels=["Q2", "Q3", "Q4"],
               ylim=(-.85, 18), xlim=(-.25, 2.25))
        ax.set_title(f"RM {amount:,}", loc="left", weight="bold")
        ax.yaxis.set_major_formatter(PercentFormatter(100, decimals=0))
        ax.spines[:].set_visible(False)
        ax.grid(axis="y", alpha=.2)
    fig.suptitle("Median quoted cost of sending money from Malaysia in 2022",
                 x=.065, ha="left", weight="bold", fontsize=15)
    axes[0].legend(loc="upper left", frameon=False, fontsize=9)
    fig.text(.065, .04, "Source: World Bank Remittance Prices Worldwide  |  All retained quotes. Provider mix may vary by quarter.", fontsize=9)
    fig.subplots_adjust(top=.78, bottom=.16, left=.07, right=.98, wspace=.12)
    fig.savefig(path, dpi=175)
    plt.close(fig)


if __name__ == "__main__":
    data = ROOT / "data" / "processed"
    med, gaps = compare(pd.read_csv(data / "eda/quarterly_costs.csv"),
                        pd.read_csv(data / "sql_results/change_summary.csv"))
    out = ROOT / "docs" / "figures"
    out.mkdir(parents=True, exist_ok=True)
    med.to_csv(out / "quarterly_comparison.csv", float_format="%.3f")
    gaps.to_csv(out / "matched_gaps.csv", float_format="%.3f")
    plot(med, out / "costs_2022.png")
    print(med.to_string(), gaps.round(3).to_string(), out, sep="\n\n")
