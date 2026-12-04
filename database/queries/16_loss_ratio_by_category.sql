WITH premium_by_category AS (
    SELECT
        policies.product_category,
        SUM(premium_payments.paid_amount) AS premium_collected
    FROM policies
    JOIN premium_payments
        ON premium_payments.policy_id = policies.policy_id
    GROUP BY policies.product_category
),
claims_by_category AS (
    SELECT
        claim_category AS product_category,
        SUM(amount_paid) AS claims_paid
    FROM claims
    GROUP BY claim_category
)
SELECT
    premium_by_category.product_category,
    ROUND(
        COALESCE(claims_by_category.claims_paid, 0) * 100.0 /
        NULLIF(premium_by_category.premium_collected, 0),
        2
    ) AS loss_ratio_pct
FROM premium_by_category
LEFT JOIN claims_by_category
    ON claims_by_category.product_category =
        premium_by_category.product_category
ORDER BY loss_ratio_pct DESC;
