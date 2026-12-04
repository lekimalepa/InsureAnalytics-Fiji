SELECT
    COUNT(*) AS active_policies
FROM policies
WHERE policy_status = 'Active';
