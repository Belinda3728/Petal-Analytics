# Petal Analytics — Financial Analysis Engine

A transparent **SQL + Python** engine that turns a small business's
financial statements into the ratios, trends, warnings and plain-English
summary a busy owner or manager actually needs — the kind of analysis a
business would otherwise need to hire a data analyst for.

Built to reflect a background combining **chartered accounting** with
**data analysis**: the accounting decides *which* numbers matter; the
data work makes them repeatable, queryable and explainable.

## What it does

1. **Ratios** — liquidity, leverage, profitability and efficiency
2. **Trend** — period-over-period movement on the headline figures
3. **Forecast** — a simple next-period projection (naive by design; needs more history to be statistical)
4. **Health score + red flags** — a transparent 0–100 score with named warnings
5. **Management summary** — a plain-English brief a board could read in 30 seconds

## The ratios

| Ratio | What it answers |
|---|---|
| Current / Quick ratio | Can the business cover short-term obligations? |
| Working capital | Short-term cushion, in dollars |
| Debt-to-equity | How much it leans on debt vs owner funds |
| Gross / Net margin | Profitability before and after overheads |
| Return on equity / assets | How well owner funds and assets generate profit |
| Inventory turnover | How many times a year stock sells through |
| Receivable days | Average days to collect from customers |

## Run it

```bash
pip install -r requirements.txt
python src/analysis.py
```

Sample output (demo data):

```
MANAGEMENT SUMMARY - FY2025
============================
Overall health: Watch (70/100)

Profitability: net margin 4.9%, return on equity 24.8%.
Liquidity: current ratio 1.74, working capital 79,000.
Efficiency: collecting receivables in ~49 days; inventory turns 4.5x per year.
Outlook: on current trend, working capital trends down to ~67,000 next period.

Red flags for management attention:
  - Quick ratio below 1 - tight liquidity once inventory is excluded.
  - Net margin is shrinking versus the prior period.
  - Working capital is falling versus the prior period.
```

## Structure

```
petal-analytics/
├── README.md
├── requirements.txt
├── sql/
│   ├── schema.sql      # financial-statement data model
│   └── ratios.sql      # ratios, trend, red flags (CTEs, FILTER, LAG, CASE)
├── src/
│   └── analysis.py     # full analysis engine (pandas)
└── data/
    ├── balance_sheet.csv
    └── income_statement.csv
```

The SQL and Python express the **same** financial logic two ways — SQL to
compute inside a database, Python to compute in a data pipeline.

## Roadmap

- CSV / Xero / MYOB import for real ingestion
- Multi-period rolling cash-flow forecast
- Anomaly detection on line items vs prior periods
- Industry benchmarking

---

*Part of [Petal Studio](https://petalstudiohq.com), a suite of independent web apps.*