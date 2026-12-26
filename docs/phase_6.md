# Does a low fee mean a low total price?

From the repository root run these commands in the active Python environment.

    python -m unittest discover -s tests -p "test_pricing_sql.py" -v
    python src/build_database.py

The builder reads quotes_clean.csv, quotes_review.csv and sheet_audit.csv under data/processed. It regenerates only its own pricing.sqlite and six CSVs in data/processed/sql_results. Close these files before rerunning. No extra packages or SQLite server are needed.

## Read the results

- coverage.csv reconciles all amount rows. Each source row contributes two amount bands.
- quarterly_summary.csv gives each clean quote equal weight. Compare observations and mean_cost_pct with the Phase 5 quarterly_costs.csv on destination, quarter, amount band and principal. Provider mix can shift over time.
- fee_comparisons.csv groups retained MYR quotes by destination, quarter, amount band, principal, payment instrument, access point, pickup method and speed. Missing or unknown service fields are excluded. Earlier surveys lack some matching fields. At least two distinct firm labels must be present. Firm aliases and within-quarter changes can affect results.
- fee_summary.csv counts each eligible group once. A reversal occurs if even the cheapest total among minimum-fee quotes exceeds the lowest total, rounded to sen. A blank rate means there are no eligible groups. Divide matched_rows by clean_rows to assess coverage before interpreting a rate.

For a hand check, compare two fictitious RM100 offers. A charges RM1 plus 4% FX and B charges RM2 plus 2% FX. A has the lower fee but costs RM5 against RM4 for B. The gap is RM1. The SQL uses the published total percentage, which already includes the fee. Do not add it twice.

## Try this in SQLite

Open the generated database with any SQLite client. Inspect the biggest observed differences using the following query.

```sql
SELECT destination_code, quarter, lcu_amount, providers,
       lowest_fee_rm, best_fee_first_rm, best_total_rm, gap_rm
FROM fee_comparisons
WHERE gap_rm > 0
ORDER BY gap_rm DESC
LIMIT 10;
```

These are historical quotes. The gap measures the difference between price comparisons. Actual customer choices and realised savings are unknown.

The World Bank, Remittance Prices Worldwide, available at http://remittanceprices.worldbank.org

## Investigating the 2022 Bangladesh price increase

For RM610, the median Bangladesh cost rose from 1.63% to 15.63% between Q2 and Q3 2022. Median FX margin increased from 0.06% to 14.81% while the median fee stayed near 1.64%. The same 29 quotes per quarter and 20 providers by count do not guarantee the same services.

Use matched_2022.csv for individual pairs and change_summary.csv for mean changes in percentage points. Match on provider label, route, amount and band, funding, access, payout and speed. Average multiple quotes per service within each quarter, then give each matched service equal weight. These means can differ from the original medians. Missing groups indicate no eligible matches. The comparison is descriptive and cannot establish a cause.
