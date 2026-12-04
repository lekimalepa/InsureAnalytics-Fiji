SELECT
    claim_status,
    COUNT(*) AS total
FROM claims
GROUP BY claim_status
ORDER BY total DESC;
