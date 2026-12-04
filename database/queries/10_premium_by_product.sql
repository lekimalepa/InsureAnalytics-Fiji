SELECT
    product_name,
    ROUND(AVG(annual_premium), 2) AS average_premium,
    COUNT(*) AS policies
FROM policies
GROUP BY product_name
ORDER BY average_premium DESC;
