SELECT
    claim_category,
    ROUND(AVG(claim_amount), 2) AS average_claim_severity
FROM claims
GROUP BY claim_category
ORDER BY average_claim_severity DESC;
