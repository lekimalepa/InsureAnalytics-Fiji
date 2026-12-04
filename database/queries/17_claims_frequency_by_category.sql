WITH policies_by_category AS (
    SELECT
        product_category AS claim_category,
        COUNT(*) AS total_policies
    FROM policies
    GROUP BY product_category
),
claims_by_category AS (
    SELECT
        claim_category,
        COUNT(*) AS total_claims
    FROM claims
    GROUP BY claim_category
)
SELECT
    policies_by_category.claim_category,
    ROUND(
        COALESCE(claims_by_category.total_claims, 0) * 100.0 /
        NULLIF(policies_by_category.total_policies, 0),
        2
    ) AS claims_frequency_per_100_policies
FROM policies_by_category
LEFT JOIN claims_by_category
    ON claims_by_category.claim_category =
        policies_by_category.claim_category
ORDER BY claims_frequency_per_100_policies DESC;
