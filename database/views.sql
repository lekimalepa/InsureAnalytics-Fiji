DROP VIEW IF EXISTS view_collection_rate;

CREATE VIEW view_collection_rate AS
SELECT
    ROUND(
        SUM(paid_amount) * 100.0 / NULLIF(SUM(due_amount), 0),
        2
    ) AS collection_rate_pct
FROM premium_payments;

DROP VIEW IF EXISTS view_policy_status;

CREATE VIEW view_policy_status AS
SELECT
    policy_status,
    COUNT(*) AS total
FROM policies
GROUP BY policy_status;

DROP VIEW IF EXISTS view_policy_risk_band;

CREATE VIEW view_policy_risk_band AS
SELECT
    risk_band,
    COUNT(*) AS total
FROM policies
GROUP BY risk_band;

DROP VIEW IF EXISTS view_total_premium;

CREATE VIEW view_total_premium AS
SELECT
    ROUND(SUM(paid_amount), 2) AS total_premium_collected
FROM premium_payments;

DROP VIEW IF EXISTS view_active_policies;

CREATE VIEW view_active_policies AS
SELECT
    COUNT(*) AS active_policies
FROM policies
WHERE policy_status = 'Active';

DROP VIEW IF EXISTS view_loss_ratio;

CREATE VIEW view_loss_ratio AS
SELECT
    ROUND(
        (
            SELECT SUM(amount_paid)
            FROM claims
        ) * 100.0 / NULLIF(
            (
                SELECT SUM(paid_amount)
                FROM premium_payments
            ),
            0
        ),
        2
    ) AS loss_ratio_pct;

DROP VIEW IF EXISTS view_loss_ratio_by_category;

CREATE VIEW view_loss_ratio_by_category AS
WITH premium_by_category AS (
    SELECT
        policy.product_category,
        SUM(payment.paid_amount) AS premium_collected
    FROM policies AS policy
    JOIN premium_payments AS payment
        ON payment.policy_id = policy.policy_id
    GROUP BY policy.product_category
),
claims_by_category AS (
    SELECT
        claim_category AS product_category,
        SUM(amount_paid) AS claims_paid
    FROM claims
    GROUP BY claim_category
)
SELECT
    premium.product_category AS claim_category,
    ROUND(
        COALESCE(claims.claims_paid, 0) * 100.0 /
            NULLIF(premium.premium_collected, 0),
        2
    ) AS loss_ratio_pct
FROM premium_by_category AS premium
LEFT JOIN claims_by_category AS claims
    ON claims.product_category = premium.product_category;

DROP VIEW IF EXISTS view_premium_by_region;

CREATE VIEW view_premium_by_region AS
SELECT
    customer_region,
    ROUND(SUM(annual_premium), 2) AS total_annual_premium
FROM policies
GROUP BY customer_region;

DROP VIEW IF EXISTS view_premium_by_product;

CREATE VIEW view_premium_by_product AS
SELECT
    product_name,
    ROUND(AVG(annual_premium), 2) AS average_premium,
    COUNT(*) AS policy_count
FROM policies
GROUP BY product_name;

DROP VIEW IF EXISTS view_total_claims;

CREATE VIEW view_total_claims AS
SELECT
    COUNT(*) AS total_claims
FROM claims;

DROP VIEW IF EXISTS view_claim_status;

CREATE VIEW view_claim_status AS
SELECT
    claim_status,
    COUNT(*) AS total
FROM claims
GROUP BY claim_status;

DROP VIEW IF EXISTS view_claims_by_category;

CREATE VIEW view_claims_by_category AS
SELECT
    claim_category,
    COUNT(*) AS total_claims
FROM claims
GROUP BY claim_category;

DROP VIEW IF EXISTS view_policies_by_region;

CREATE VIEW view_policies_by_region AS
SELECT
    customer_region,
    COUNT(*) AS policies
FROM policies
GROUP BY customer_region;

DROP VIEW IF EXISTS view_latest_load;

CREATE VIEW view_latest_load AS
SELECT
    MAX(load_timestamp) AS latest_load_timestamp
FROM etl_log;

DROP VIEW IF EXISTS monthly_premium_summary;

CREATE VIEW monthly_premium_summary AS
SELECT
    strftime('%Y-%m', due_date) AS month,
    ROUND(SUM(due_amount), 2) AS premium_due,
    ROUND(SUM(paid_amount), 2) AS premium_collected,
    COUNT(*) AS payment_count
FROM premium_payments
WHERE due_date IS NOT NULL
GROUP BY strftime('%Y-%m', due_date);

DROP VIEW IF EXISTS monthly_collection_rate;

CREATE VIEW monthly_collection_rate AS
SELECT
    strftime('%Y-%m', due_date) AS month,
    ROUND(
        SUM(paid_amount) * 100.0 / NULLIF(SUM(due_amount), 0),
        2
    ) AS collection_rate_pct
FROM premium_payments
WHERE due_date IS NOT NULL
GROUP BY strftime('%Y-%m', due_date);

DROP VIEW IF EXISTS monthly_claim_summary;

CREATE VIEW monthly_claim_summary AS
SELECT
    strftime('%Y-%m', claim_date) AS month,
    COUNT(*) AS total_claims,
    ROUND(SUM(claim_amount), 2) AS total_claim_amount,
    ROUND(SUM(amount_paid), 2) AS total_claims_paid
FROM claims
WHERE claim_date IS NOT NULL
GROUP BY strftime('%Y-%m', claim_date);

DROP VIEW IF EXISTS view_data_quality_record_counts;

CREATE VIEW view_data_quality_record_counts AS
SELECT 'Customers' AS data_set, COUNT(*) AS record_count FROM customers
UNION ALL
SELECT 'Products', COUNT(*) FROM products
UNION ALL
SELECT 'Policies', COUNT(*) FROM policies
UNION ALL
SELECT 'Payments', COUNT(*) FROM premium_payments
UNION ALL
SELECT 'Claims', COUNT(*) FROM claims;

DROP VIEW IF EXISTS view_data_quality_checks;

CREATE VIEW view_data_quality_checks AS
WITH quality_checks AS (
    SELECT
        'Completeness' AS quality_dimension,
        'Missing required customer values' AS check_name,
        COALESCE(SUM(
            (customer_id IS NULL) +
            (first_name IS NULL) +
            (last_name IS NULL) +
            (age IS NULL) +
            (gender IS NULL) +
            (region IS NULL) +
            (district IS NULL) +
            (customer_since IS NULL) +
            (customer_tenure_years IS NULL) +
            (income_band IS NULL) +
            (estimated_annual_income IS NULL)
        ), 0) AS failures,
        COUNT(*) * 11 AS records_checked
    FROM customers

    UNION ALL

    SELECT
        'Completeness',
        'Missing required product values',
        COALESCE(SUM(
            (product_id IS NULL) +
            (product_name IS NULL) +
            (product_category IS NULL) +
            (annual_base_premium IS NULL)
        ), 0),
        COUNT(*) * 4
    FROM products

    UNION ALL

    SELECT
        'Completeness',
        'Missing required policy values',
        COALESCE(SUM(
            (policy_id IS NULL) +
            (customer_id IS NULL) +
            (product_id IS NULL) +
            (product_name IS NULL) +
            (product_category IS NULL) +
            (payment_frequency IS NULL) +
            (annual_premium IS NULL) +
            (premium_income_ratio IS NULL) +
            (history_due_payments IS NULL) +
            (paid_payments IS NULL) +
            (missed_payments IS NULL) +
            (payment_compliance_rate IS NULL) +
            (risk_score IS NULL) +
            (risk_band IS NULL) +
            (policy_status IS NULL) +
            (customer_region IS NULL)
        ), 0),
        COUNT(*) * 16
    FROM policies

    UNION ALL

    SELECT
        'Completeness',
        'Missing required payment values',
        COALESCE(SUM(
            (payment_id IS NULL) +
            (policy_id IS NULL) +
            (customer_id IS NULL) +
            (payment_frequency IS NULL) +
            (due_date IS NULL) +
            (due_amount IS NULL) +
            (paid_amount IS NULL) +
            (payment_status IS NULL)
        ), 0),
        COUNT(*) * 8
    FROM premium_payments

    UNION ALL

    SELECT
        'Completeness',
        'Missing required claim values',
        COALESCE(SUM(
            (claim_id IS NULL) +
            (claim_date IS NULL) +
            (policy_id IS NULL) +
            (customer_id IS NULL) +
            (claim_category IS NULL) +
            (claim_amount IS NULL) +
            (claim_status IS NULL) +
            (amount_paid IS NULL)
        ), 0),
        COUNT(*) * 8
    FROM claims

    UNION ALL

    SELECT
        'Uniqueness',
        'Duplicate customer IDs',
        COALESCE((
            SELECT SUM(duplicate_rows)
            FROM (
                SELECT COUNT(*) - 1 AS duplicate_rows
                FROM customers
                WHERE customer_id IS NOT NULL
                GROUP BY customer_id
                HAVING COUNT(*) > 1
            )
        ), 0),
        COUNT(*)
    FROM customers

    UNION ALL

    SELECT
        'Uniqueness',
        'Duplicate product IDs',
        COALESCE((
            SELECT SUM(duplicate_rows)
            FROM (
                SELECT COUNT(*) - 1 AS duplicate_rows
                FROM products
                WHERE product_id IS NOT NULL
                GROUP BY product_id
                HAVING COUNT(*) > 1
            )
        ), 0),
        COUNT(*)
    FROM products

    UNION ALL

    SELECT
        'Uniqueness',
        'Duplicate policy IDs',
        COALESCE((
            SELECT SUM(duplicate_rows)
            FROM (
                SELECT COUNT(*) - 1 AS duplicate_rows
                FROM policies
                WHERE policy_id IS NOT NULL
                GROUP BY policy_id
                HAVING COUNT(*) > 1
            )
        ), 0),
        COUNT(*)
    FROM policies

    UNION ALL

    SELECT
        'Uniqueness',
        'Duplicate payment IDs',
        COALESCE((
            SELECT SUM(duplicate_rows)
            FROM (
                SELECT COUNT(*) - 1 AS duplicate_rows
                FROM premium_payments
                WHERE payment_id IS NOT NULL
                GROUP BY payment_id
                HAVING COUNT(*) > 1
            )
        ), 0),
        COUNT(*)
    FROM premium_payments

    UNION ALL

    SELECT
        'Uniqueness',
        'Duplicate claim IDs',
        COALESCE((
            SELECT SUM(duplicate_rows)
            FROM (
                SELECT COUNT(*) - 1 AS duplicate_rows
                FROM claims
                WHERE claim_id IS NOT NULL
                GROUP BY claim_id
                HAVING COUNT(*) > 1
            )
        ), 0),
        COUNT(*)
    FROM claims

    UNION ALL

    SELECT
        'Validity',
        'Customer domains and ages',
        COALESCE(SUM(CASE
            WHEN age NOT BETWEEN 18 AND 80
                OR gender NOT IN ('Male', 'Female')
                OR region NOT IN ('Central', 'Western', 'Northern', 'Eastern')
                OR income_band NOT IN ('Low', 'Medium', 'High', 'Premium')
                OR estimated_annual_income <= 0
                OR customer_tenure_years NOT BETWEEN 0 AND 10
            THEN 1 ELSE 0
        END), 0),
        COUNT(*)
    FROM customers

    UNION ALL

    SELECT
        'Validity',
        'Product categories and premiums',
        COALESCE(SUM(CASE
            WHEN product_category NOT IN ('Life', 'Medical', 'Accident', 'Savings')
                OR annual_base_premium < 0
            THEN 1 ELSE 0
        END), 0),
        COUNT(*)
    FROM products

    UNION ALL

    SELECT
        'Validity',
        'Policy statuses, regions, frequencies, and premiums',
        COALESCE(SUM(CASE
            WHEN policy_status NOT IN (
                    'Active', 'At Risk', 'Watch', 'Lapsed', 'Cancelled'
                )
                OR customer_region NOT IN ('Central', 'Western', 'Northern', 'Eastern')
                OR product_category NOT IN ('Life', 'Medical', 'Accident', 'Savings')
                OR payment_frequency NOT IN ('Monthly', 'Quarterly', 'Annually')
                OR annual_premium < 0
                OR premium_income_ratio < 0
                OR history_due_payments < 1
                OR paid_payments < 0
                OR missed_payments < 0
                OR paid_payments + missed_payments != history_due_payments
                OR payment_compliance_rate NOT BETWEEN 0 AND 1
                OR ABS(
                    payment_compliance_rate -
                    (1.0 * paid_payments / NULLIF(history_due_payments, 0))
                ) > 0.0001
                OR risk_score NOT BETWEEN 0 AND 100
                OR risk_band NOT IN ('Low', 'Medium', 'High', 'Critical')
                OR risk_band IS NOT CASE
                    WHEN risk_score <= 30 THEN 'Low'
                    WHEN risk_score <= 60 THEN 'Medium'
                    WHEN risk_score <= 80 THEN 'High'
                    ELSE 'Critical'
                END
            THEN 1 ELSE 0
        END), 0),
        COUNT(*)
    FROM policies

    UNION ALL

    SELECT
        'Validity',
        'Payment statuses, dates, frequencies, and amounts',
        COALESCE(SUM(CASE
            WHEN payment_status NOT IN ('Paid', 'Missed')
                OR payment_frequency NOT IN ('Monthly', 'Quarterly', 'Annually')
                OR date(due_date) IS NULL
                OR due_amount < 0
                OR paid_amount < 0
                OR paid_amount > due_amount
                OR (payment_date IS NOT NULL AND date(payment_date) IS NULL)
                OR (payment_status = 'Paid' AND payment_date IS NULL)
                OR (payment_status = 'Missed' AND payment_date IS NOT NULL)
            THEN 1 ELSE 0
        END), 0),
        COUNT(*)
    FROM premium_payments

    UNION ALL

    SELECT
        'Validity',
        'Claim statuses, categories, and amounts',
        COALESCE(SUM(CASE
            WHEN date(claim_date) IS NULL
                OR claim_status NOT IN ('Paid', 'Approved', 'Pending', 'Declined')
                OR claim_category NOT IN ('Life', 'Medical', 'Accident', 'Savings')
                OR claim_amount < 0
                OR amount_paid < 0
                OR amount_paid > claim_amount
            THEN 1 ELSE 0
        END), 0),
        COUNT(*)
    FROM claims

    UNION ALL

    SELECT
        'Consistency',
        'Policy customer, product, and region references',
        COUNT(*),
        (SELECT COUNT(*) FROM policies)
    FROM policies AS policy
    LEFT JOIN customers AS customer
        ON customer.customer_id = policy.customer_id
    LEFT JOIN products AS product
        ON product.product_id = policy.product_id
    WHERE customer.customer_id IS NULL
        OR product.product_id IS NULL
        OR policy.customer_region IS NOT customer.region
        OR policy.product_name IS NOT product.product_name
        OR policy.product_category IS NOT product.product_category
        OR ABS(
            policy.premium_income_ratio -
            (1.0 * policy.annual_premium / NULLIF(customer.estimated_annual_income, 0))
        ) > 0.0001

    UNION ALL

    SELECT
        'Consistency',
        'Policy risk scores match documented factors',
        COUNT(*),
        (SELECT COUNT(*) FROM policies)
    FROM policies AS policy
    JOIN customers AS customer
        ON customer.customer_id = policy.customer_id
    WHERE policy.risk_score IS NOT MIN(
        CAST(
            (
                CASE WHEN customer.age < 30 THEN 10 ELSE 0 END +
                CASE WHEN policy.premium_income_ratio > 0.08 THEN 30 ELSE 0 END +
                CASE WHEN policy.payment_frequency = 'Monthly' THEN 15 ELSE 0 END +
                policy.missed_payments * 12 +
                CASE
                    WHEN customer.customer_tenure_years < 2 THEN 15
                    ELSE 0
                END
            ) *
            CASE policy.customer_region
                WHEN 'Central' THEN 1.00
                WHEN 'Western' THEN 1.10
                WHEN 'Northern' THEN 1.15
                WHEN 'Eastern' THEN 1.20
            END
            AS INTEGER
        ),
        100
    )

    UNION ALL

    SELECT
        'Consistency',
        'Policy payment features match first six months',
        COUNT(*),
        (SELECT COUNT(*) FROM policies)
    FROM policies AS policy
    LEFT JOIN (
        SELECT
            policy_id,
            COUNT(*) AS due_payments,
            SUM(CASE WHEN payment_status = 'Paid' THEN 1 ELSE 0 END) AS paid_payments,
            SUM(CASE WHEN payment_status = 'Missed' THEN 1 ELSE 0 END) AS missed_payments,
            ROUND(
                SUM(CASE WHEN payment_status = 'Paid' THEN 1.0 ELSE 0 END) /
                    NULLIF(COUNT(*), 0),
                4
            ) AS payment_compliance_rate
        FROM premium_payments
        WHERE strftime('%Y-%m', due_date) < strftime(
            '%Y-%m',
            date(
                (SELECT MIN(due_date) FROM premium_payments),
                'start of month',
                '+6 months'
            )
        )
        GROUP BY policy_id
    ) AS history
        ON history.policy_id = policy.policy_id
    WHERE history.policy_id IS NULL
        OR policy.history_due_payments IS NOT history.due_payments
        OR policy.paid_payments IS NOT history.paid_payments
        OR policy.missed_payments IS NOT history.missed_payments
        OR ABS(
            policy.payment_compliance_rate - history.payment_compliance_rate
        ) > 0.0001

    UNION ALL

    SELECT
        'Consistency',
        'Policy status matches follow-up payment behavior',
        COUNT(*),
        (SELECT COUNT(*) FROM policies)
    FROM policies AS policy
    LEFT JOIN (
        SELECT
            policy_id,
            ROUND(
                SUM(CASE WHEN payment_status = 'Paid' THEN 1.0 ELSE 0 END) /
                    NULLIF(COUNT(*), 0),
                4
            ) AS payment_compliance_rate
        FROM premium_payments
        WHERE strftime('%Y-%m', due_date) >= strftime(
            '%Y-%m',
            date(
                (SELECT MIN(due_date) FROM premium_payments),
                'start of month',
                '+6 months'
            )
        )
        GROUP BY policy_id
    ) AS followup
        ON followup.policy_id = policy.policy_id
    WHERE policy.payment_frequency IN ('Monthly', 'Quarterly')
        AND policy.policy_status != 'Cancelled'
        AND (
            followup.policy_id IS NULL
            OR policy.policy_status IS NOT CASE
                WHEN followup.payment_compliance_rate >= 0.95 THEN 'Active'
                WHEN followup.payment_compliance_rate >= 0.80 THEN 'At Risk'
                WHEN followup.payment_compliance_rate >= 0.60 THEN 'Watch'
                ELSE 'Lapsed'
            END
        )

    UNION ALL

    SELECT
        'Consistency',
        'Orphan payment references',
        COUNT(*),
        (SELECT COUNT(*) FROM premium_payments)
    FROM premium_payments AS payment
    LEFT JOIN policies AS policy
        ON policy.policy_id = payment.policy_id
    LEFT JOIN customers AS customer
        ON customer.customer_id = payment.customer_id
    WHERE policy.policy_id IS NULL
        OR customer.customer_id IS NULL

    UNION ALL

    SELECT
        'Consistency',
        'Payment policy and customer references',
        COUNT(*),
        (SELECT COUNT(*) FROM premium_payments)
    FROM premium_payments AS payment
    JOIN policies AS policy
        ON policy.policy_id = payment.policy_id
    JOIN customers AS customer
        ON customer.customer_id = payment.customer_id
    WHERE policy.customer_id IS NOT payment.customer_id
        OR policy.payment_frequency IS NOT payment.payment_frequency

    UNION ALL

    SELECT
        'Consistency',
        'Claim policy, customer, and category references',
        COUNT(*),
        (SELECT COUNT(*) FROM claims)
    FROM claims AS claim
    LEFT JOIN policies AS policy
        ON policy.policy_id = claim.policy_id
    WHERE policy.policy_id IS NULL
        OR policy.customer_id IS NOT claim.customer_id
        OR policy.product_category IS NOT claim.claim_category

    UNION ALL

    SELECT
        'Timeliness',
        'Latest ETL load is within 24 hours',
        CASE
            WHEN latest_load_timestamp IS NULL
                OR ABS(julianday('now') - julianday(latest_load_timestamp)) > 1
            THEN 1 ELSE 0
        END,
        1
    FROM view_latest_load
)
SELECT
    quality_dimension,
    check_name,
    failures,
    records_checked,
    CASE
        WHEN failures = 0 AND records_checked > 0 THEN 1
        ELSE 0
    END AS passed
FROM quality_checks;
