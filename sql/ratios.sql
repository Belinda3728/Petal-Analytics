-- ============================================================
-- Petal Analytics -- Ratio analysis in SQL
--
-- Demonstrates: CTEs, conditional aggregation (FILTER),
-- window functions (LAG), and CASE-based red-flag logic.
--
-- Pattern: collapse line items into per-period category totals,
-- derive ratios from those totals, then add period-over-period
-- movement and simple health flags.
-- ============================================================

-- 1. Category totals per period (conditional aggregation) --------------
WITH totals AS (
    SELECT
        p.period_id,
        p.label,
        p.period_end,
        SUM(sl.amount) FILTER (WHERE a.category = 'current_asset')         AS current_assets,
        SUM(sl.amount) FILTER (WHERE a.category = 'non_current_asset')     AS non_current_assets,
        SUM(sl.amount) FILTER (WHERE a.category = 'current_liability')     AS current_liabilities,
        SUM(sl.amount) FILTER (WHERE a.category = 'non_current_liability') AS non_current_liabilities,
        SUM(sl.amount) FILTER (WHERE a.category = 'equity')               AS equity,
        SUM(sl.amount) FILTER (WHERE a.category = 'revenue')             AS revenue,
        SUM(sl.amount) FILTER (WHERE a.category = 'cogs')               AS cogs,
        SUM(sl.amount) FILTER (WHERE a.category = 'operating_expense')  AS operating_expense,
        SUM(sl.amount) FILTER (WHERE a.name = 'Inventory')             AS inventory,
        SUM(sl.amount) FILTER (WHERE a.name = 'Accounts receivable')  AS accounts_receivable
    FROM period p
    JOIN statement_line sl ON sl.period_id = p.period_id
    JOIN account a         ON a.account_id = sl.account_id
    GROUP BY p.period_id, p.label, p.period_end
),

-- 2. Building blocks (totals derived from the above) -------------------
blocks AS (
    SELECT
        period_id, label, period_end,
        current_assets, current_liabilities, equity, revenue, cogs, inventory, accounts_receivable,
        (current_assets + non_current_assets)               AS total_assets,
        (current_liabilities + non_current_liabilities)     AS total_liabilities,
        (revenue - cogs - operating_expense)                AS net_income
    FROM totals
),

-- 3. Ratios ------------------------------------------------------------
ratios AS (
    SELECT
        label,
        period_end,
        current_assets, current_liabilities, equity,
        ROUND(current_assets / NULLIF(current_liabilities, 0), 2)                            AS current_ratio,
        ROUND((current_assets - COALESCE(inventory,0)) / NULLIF(current_liabilities, 0), 2)  AS quick_ratio,
        (current_assets - current_liabilities)                                               AS working_capital,
        ROUND(total_liabilities / NULLIF(equity, 0), 2)                                      AS debt_to_equity,
        ROUND((revenue - cogs) / NULLIF(revenue, 0), 4)                                      AS gross_margin,
        ROUND(net_income / NULLIF(revenue, 0), 4)                                            AS net_margin,
        ROUND(net_income / NULLIF(equity, 0), 4)                                             AS return_on_equity,
        ROUND(net_income / NULLIF(total_assets, 0), 4)                                       AS return_on_assets,
        ROUND(cogs / NULLIF(inventory, 0), 2)                                                AS inventory_turnover,
        ROUND(accounts_receivable * 365.0 / NULLIF(revenue, 0), 0)                           AS receivable_days
    FROM blocks
)

-- 4. Add prior-period movement (window fn) + red flags (CASE) ----------
SELECT
    label AS period,
    current_ratio,
    ROUND(current_ratio - LAG(current_ratio) OVER (ORDER BY period_end), 2) AS current_ratio_change,
    quick_ratio,
    working_capital,
    debt_to_equity,
    net_margin,
    return_on_equity,
    inventory_turnover,
    receivable_days,
    -- simple red-flag column built with CASE
    CASE
        WHEN current_ratio < 1                  THEN 'LIQUIDITY RISK'
        WHEN debt_to_equity > 2                 THEN 'HIGH LEVERAGE'
        WHEN net_margin < 0                     THEN 'UNPROFITABLE'
        WHEN net_margin < LAG(net_margin) OVER (ORDER BY period_end) THEN 'MARGIN DECLINING'
        ELSE 'OK'
    END AS red_flag
FROM ratios
ORDER BY period_end;