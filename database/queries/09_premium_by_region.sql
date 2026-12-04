SELECT
    customer_region,
    ROUND(SUM(annual_premium), 2) AS total_annual_premium
FROM policies
GROUP BY customer_region
ORDER BY total_annual_premium DESC;
