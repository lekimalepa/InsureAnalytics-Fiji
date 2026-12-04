SELECT
    ROUND(
        SUM(
            CASE
                WHEN policy_status = 'Lapsed' THEN 1
                ELSE 0
            END
        ) * 100.0 / NULLIF(COUNT(*), 0),
        2
    ) AS lapse_rate_pct
FROM policies;
