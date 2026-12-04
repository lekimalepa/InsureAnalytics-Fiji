SELECT
    ROUND(
        (SELECT COUNT(*) FROM claims) * 100.0 /
        NULLIF((SELECT COUNT(*) FROM policies), 0),
        2
    ) AS claims_frequency_per_100_policies;
