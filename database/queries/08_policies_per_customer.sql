SELECT
    ROUND(AVG(policy_count), 2) AS avg_policies_per_customer
FROM (
    SELECT
        customer_id,
        COUNT(*) AS policy_count
    FROM policies
    GROUP BY customer_id
) AS customer_policy_counts;
