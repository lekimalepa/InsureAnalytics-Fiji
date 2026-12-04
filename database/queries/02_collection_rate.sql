SELECT
    ROUND(
        SUM(paid_amount) * 100.0 / NULLIF(SUM(due_amount), 0),
        2
    ) AS collection_rate_pct
FROM premium_payments;
