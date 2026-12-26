# Why did quoted costs rise for transfers to Bangladesh in Q3 2022?

For RM610 transfers from Malaysia, the median quoted cost to Bangladesh rose from 1.63% in Q2 to 15.63% in Q3. It fell to 9.48% in Q4, still 7.85 percentage points above Q2. The RM1,530 series followed a similar path.

![Median quoted costs from Malaysia to Bangladesh and Indonesia](figures/costs_2022.png)

## Did the increase persist when comparing the same services?

Yes. Across 23 matched Bangladesh service pairs per amount from 20 providers, the average increase was about 10.3 percentage points. Almost all of that movement came from the measured exchange-rate margin. The fee component changed by less than 0.04 percentage points in either direction.

| Amount | Bangladesh change | Indonesia change | Difference in changes |
|---|---:|---:|---:|
| RM610 | +10.319 pp | +0.485 pp | +9.834 pp |
| RM1,530 | +10.367 pp | +0.483 pp | +9.884 pp |

The table uses Q3 minus Q2 means for matched services. Indonesia has 26 service pairs from 22 providers per amount. The chart uses all retained quotes each quarter, so changes in service mix can also affect its medians. Each amount is analysed separately. Rounding can affect component totals.

## Market context and limits

[Bangladesh Bank, September 2022, p. 31](https://www.bb.org.bd/pub/monthly/selectedecooind/mejecoindseptember2022.pdf#page=31) reported 5.93% taka depreciation against the US dollar from end-June to end-September, with an end-September rate of BDT 99.34 per USD including intervention. The [IMF country report, p. 10](https://www.imf.org/-/media/files/publications/cr/2023/english/1bgdea2023001.pdf#page=10) describes multiple exchange rates for different market participants.

These observations provide context. The USD exchange rate measures a different quantity from the margin between a provider quote and the survey benchmark for a transfer from Malaysia. Quote dates may differ from month-end dates. The comparison with Indonesia cannot establish causation or determine provider profits.

## Product recommendation

Display the recipient payout alongside the explicit fee. Before attributing the spike to provider pricing, audit the survey benchmark against same-day MYR/BDT rates and check whether collection dates clustered around market changes.

## Reproduce

Run `python src/macro_analysis.py` after the quarterly and SQL reports are available. The script calculates the [quarterly medians comparison](figures/quarterly_comparison.csv) and [matched differences](figures/matched_gaps.csv) from the project's World Bank Remittance Prices Worldwide summaries. The market context above was researched separately.
