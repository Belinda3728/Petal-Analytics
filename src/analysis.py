"""
Petal Analytics — financial analysis engine.

Turns a small business's financial statements into:
  1. Liquidity, leverage, profitability and efficiency ratios
  2. A period-over-period trend
  3. A naive next-period forecast
  4. A health score with red-flag detection
  5. A plain-English board / management summary

Written in plain Python + pandas so every step is transparent
and explainable. This is the analytical core of Petal Analytics.

Run:  python src/analysis.py
"""

from __future__ import annotations

from pathlib import Path
import pandas as pd


DATA_DIR = Path(__file__).resolve().parent.parent / "data"


# ====================================================================
# 1. LOADING
# ====================================================================
def load_statements(data_dir: Path = DATA_DIR) -> pd.DataFrame:
    """Load balance sheet + income statement and reshape to tidy rows.

    The CSVs are 'wide' (one column per year). We melt them into
    'long' format -- (account, category, period, amount) -- so the
    analysis never depends on how many years or what column order.
    """
    frames = []
    for name in ("balance_sheet.csv", "income_statement.csv"):
        raw = pd.read_csv(data_dir / name)
        tidy = raw.melt(
            id_vars=["account", "category"],   # keep these as labels
            var_name="period",                 # column names -> a 'period' column
            value_name="amount",               # the numbers -> an 'amount' column
        )
        frames.append(tidy)

    combined = pd.concat(frames, ignore_index=True)
    # coerce to number; blanks become 0 rather than crashing later
    combined["amount"] = pd.to_numeric(combined["amount"], errors="coerce").fillna(0.0)
    return combined


# ====================================================================
# 2. CATEGORY TOTALS  (one row per period, a column per category)
# ====================================================================
def totals_by_period(df: pd.DataFrame) -> pd.DataFrame:
    """Collapse line items into category totals, one row per period."""
    totals = (
        df.groupby(["period", "category"])["amount"]
        .sum()                    # add up all accounts within each category
        .unstack(fill_value=0.0)  # turn categories into columns
    )

    def account_total(name: str) -> pd.Series:
        return (
            df[df["account"].str.lower() == name.lower()]
            .groupby("period")["amount"].sum()
            .reindex(totals.index).fillna(0.0)
        )

    totals["inventory"] = account_total("Inventory")
    totals["accounts_receivable"] = account_total("Accounts receivable")

    totals["total_assets"] = totals.get("current_asset", 0.0) + totals.get("non_current_asset", 0.0)
    totals["total_liabilities"] = totals.get("current_liability", 0.0) + totals.get("non_current_liability", 0.0)
    totals["net_income"] = (
        totals.get("revenue", 0.0)
        - totals.get("cogs", 0.0)
        - totals.get("operating_expense", 0.0)
    )
    return totals.sort_index()


# ====================================================================
# 3. RATIOS  (liquidity, leverage, profitability, efficiency)
# ====================================================================
def compute_ratios(df: pd.DataFrame) -> pd.DataFrame:
    """Return a tidy table of ratios per period."""
    t = totals_by_period(df)

    ca  = t.get("current_asset", 0.0)
    cl  = t.get("current_liability", 0.0)
    eq  = t.get("equity", 0.0)
    rev = t.get("revenue", 0.0)
    cogs = t.get("cogs", 0.0)

    def safe(numerator, denominator):
        return numerator / denominator.replace(0, pd.NA)

    out = pd.DataFrame(index=t.index)

    # Liquidity
    out["current_ratio"] = safe(ca, cl).round(2)
    out["quick_ratio"]   = safe(ca - t["inventory"], cl).round(2)
    out["working_capital"] = (ca - cl).round(2)

    # Leverage
    out["debt_to_equity"] = safe(t["total_liabilities"], eq).round(2)

    # Profitability
    out["gross_margin"] = safe(rev - cogs, rev).round(4)
    out["net_margin"]   = safe(t["net_income"], rev).round(4)
    out["return_on_equity"] = safe(t["net_income"], eq).round(4)
    out["return_on_assets"] = safe(t["net_income"], t["total_assets"]).round(4)

    # Efficiency
    out["inventory_turnover"] = safe(cogs, t["inventory"]).round(2)
    out["receivable_days"]    = safe(t["accounts_receivable"] * 365, rev).round(0)

    return out.sort_index()


def add_trend(ratios: pd.DataFrame) -> pd.DataFrame:
    """Append period-over-period change for the headline ratios."""
    trend = ratios.copy()
    for col in ("current_ratio", "working_capital", "debt_to_equity", "net_margin"):
        trend[f"{col}_change"] = ratios[col].diff().round(4)
    return trend


# ====================================================================
# 4. FORECAST  (naive next-period projection)
# ====================================================================
def forecast_next(ratios: pd.DataFrame, metric: str = "working_capital"):
    """Next-period projection = last value + last change.

    Honest caveat: with only two periods this is a naive linear step,
    not a statistical forecast. Meaningful only with more history.
    """
    series = ratios[metric].dropna()
    if len(series) < 2:
        return None
    last_change = series.iloc[-1] - series.iloc[-2]
    return round(series.iloc[-1] + last_change, 2)


# ====================================================================
# 5. HEALTH SCORE + RED FLAGS
# ====================================================================
def health_check(ratios: pd.DataFrame) -> dict:
    """Score the latest period 0-100 and list any red flags."""
    latest = ratios.iloc[-1]
    score = 100
    flags = []

    if pd.notna(latest["current_ratio"]) and latest["current_ratio"] < 1:
        score -= 25
        flags.append("Current ratio below 1 - current liabilities exceed current assets.")
    if pd.notna(latest["quick_ratio"]) and latest["quick_ratio"] < 1:
        score -= 15
        flags.append("Quick ratio below 1 - tight liquidity once inventory is excluded.")
    if pd.notna(latest["debt_to_equity"]) and latest["debt_to_equity"] > 2:
        score -= 20
        flags.append("High leverage - debt is more than twice equity.")
    if pd.notna(latest["net_margin"]) and latest["net_margin"] < 0:
        score -= 25
        flags.append("Net loss - the business is unprofitable this period.")

    if len(ratios) >= 2:
        if ratios["net_margin"].iloc[-1] < ratios["net_margin"].iloc[-2]:
            score -= 10
            flags.append("Net margin is shrinking versus the prior period.")
        if ratios["working_capital"].iloc[-1] < ratios["working_capital"].iloc[-2]:
            score -= 5
            flags.append("Working capital is falling versus the prior period.")

    score = max(score, 0)
    band = "Strong" if score >= 80 else "Watch" if score >= 60 else "At risk"
    return {"score": score, "band": band, "flags": flags}


# ====================================================================
# 6. BOARD / MANAGEMENT SUMMARY  (plain English)
# ====================================================================
def board_summary(ratios: pd.DataFrame) -> str:
    """A short narrative a manager or board could read in 30 seconds."""
    latest = ratios.iloc[-1]
    label = ratios.index[-1]
    health = health_check(ratios)

    lines = [
        f"MANAGEMENT SUMMARY - {label}",
        "=" * (22 + len(str(label))),
        f"Overall health: {health['band']} ({health['score']}/100)",
        "",
    ]

    if pd.notna(latest["net_margin"]):
        lines.append(
            f"Profitability: net margin {latest['net_margin']:.1%}, "
            f"return on equity {latest['return_on_equity']:.1%}."
        )
    if pd.notna(latest["current_ratio"]):
        lines.append(
            f"Liquidity: current ratio {latest['current_ratio']}, "
            f"working capital {latest['working_capital']:,.0f}."
        )
    if pd.notna(latest["receivable_days"]):
        lines.append(
            f"Efficiency: collecting receivables in ~{latest['receivable_days']:.0f} days; "
            f"inventory turns {latest['inventory_turnover']:.1f}x per year."
        )

    wc_next = forecast_next(ratios, "working_capital")
    if wc_next is not None:
        direction = "up" if wc_next >= latest["working_capital"] else "down"
        lines.append(f"Outlook: on current trend, working capital trends {direction} to ~{wc_next:,.0f} next period.")

    lines.append("")
    if health["flags"]:
        lines.append("Red flags for management attention:")
        lines.extend(f"  - {f}" for f in health["flags"])
    else:
        lines.append("No red flags detected.")

    return "\n".join(lines)


# ====================================================================
# ENTRY POINT
# ====================================================================
def main() -> None:
    statements = load_statements()
    ratios = compute_ratios(statements)
    trend = add_trend(ratios)

    pd.set_option("display.width", 160)
    pd.set_option("display.max_columns", 20)

    print("\n=== Ratios & period-over-period trend ===\n")
    print(trend.to_string())
    print("\n" + board_summary(ratios) + "\n")


if __name__ == "__main__":
    main()