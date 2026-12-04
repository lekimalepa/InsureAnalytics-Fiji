SELECT
    ROUND(
        SUM(
            CASE
                WHEN payment_status = 'Missed' THEN 1
                ELSE 0
            END
        ) * 100.0 / NULLIF(COUNT(*), 0),
        2
    ) AS missed_payment_rate_pct
FROM premium_payments;
