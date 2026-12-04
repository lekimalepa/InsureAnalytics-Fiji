SELECT
    ROUND(
        (
            SELECT SUM(amount_paid)
            FROM claims
        ) * 100.0 / NULLIF(
            (
                SELECT SUM(paid_amount)
                FROM premium_payments
            ),
            0
        ),
        2
    ) AS loss_ratio_pct;
