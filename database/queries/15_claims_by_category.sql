SELECT
    claim_category,
    COUNT(*) AS total_claims
FROM claims
GROUP BY claim_category
ORDER BY total_claims DESC;
