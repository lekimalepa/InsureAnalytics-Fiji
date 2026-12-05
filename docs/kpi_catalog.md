# KPI Catalog

This catalog defines the business meaning, formula, source, owner, refresh
cadence, and intended use of each KPI in the SQL suite. Rates are expressed as
percentages unless the KPI name specifies a per-100-policy measure. The
synthetic dataset is a snapshot and does not include policy exposure periods.
`Source View` identifies the governed SQLite view when one exists; otherwise,
the KPI is currently provided by its SQL query asset.

## KPI-001 — Total Premium Collected

- **Definition:** Total amount recorded as received from premium payments.
- **Category:** Premium Analytics
- **Owner:** Finance
- **Formula:** `SUM(paid_amount)`
- **Source:** `premium_payments`
- **Source View:** `view_total_premium`
- **Frequency:** Daily
- **Purpose:** Measures premium income recorded as collected.
- **Current Value:** 1,029,091.86
- **Last Updated:** 04 Dec 2026

## KPI-002 — Collection Rate

- **Definition:** Percentage of premium due that was recorded as received.
- **Category:** Premium Analytics
- **Owner:** Finance
- **Formula:** `SUM(paid_amount) / SUM(due_amount) * 100`
- **Source:** `premium_payments`
- **Source View:** `view_collection_rate`
- **Frequency:** Daily
- **Purpose:** Measures premium collection effectiveness.
- **Current Value:** 85.77%
- **Last Updated:** 04 Dec 2026

## KPI-003 — Active Policies

- **Definition:** Count of policies whose generated outcome status is Active.
- **Category:** Policy Analytics
- **Owner:** Operations
- **Formula:** `COUNT(*) WHERE policy_status = 'Active'`
- **Source:** `policies`
- **Source View:** `view_active_policies`
- **Frequency:** Daily
- **Purpose:** Measures the size of the synthetic policy portfolio assigned an Active outcome.
- **Current Value:** 1,060 policies
- **Last Updated:** 04 Dec 2026

## KPI-004 — Lapse Rate

- **Definition:** Percentage of generated policies marked Lapsed in the observed synthetic outcome.
- **Category:** Policy Analytics
- **Owner:** Operations
- **Formula:** `Lapsed policies / Total policies * 100`
- **Source:** `policies`
- **Source View:** `view_policy_status` (rate derived from status counts)
- **Frequency:** Daily
- **Purpose:** Indicates the share of generated policies marked Lapsed. Monthly and Quarterly outcomes use follow-up payment compliance; annual policies use their available observed payment outcome and are not included in the predictive model cohort.
- **Current Value:** 9.02%
- **Last Updated:** 04 Dec 2026

## KPI-005 — Loss Ratio

- **Definition:** Claims amount recorded in `amount_paid` as a percentage of premium payments recorded as received.
- **Category:** Claims & Risk Analytics
- **Owner:** Finance / Claims
- **Formula:** `SUM(claims.amount_paid) / SUM(premium_payments.paid_amount) * 100`
- **Source:** `claims`, `premium_payments`
- **Source View:** `view_loss_ratio`
- **Frequency:** Daily
- **Purpose:** Compares the recorded claims amount with collected premium. The generator currently populates `amount_paid` for both Paid and Approved claim statuses.
- **Current Value:** 49.25%
- **Last Updated:** 04 Dec 2026

## KPI-006 — Claims Frequency

- **Definition:** Number of recorded claims per 100 policies.
- **Category:** Claims & Risk Analytics
- **Owner:** Claims / Risk
- **Formula:** `COUNT(claims) / COUNT(policies) * 100`
- **Source:** `claims`, `policies`
- **Source View:** Not materialized (SQL query asset)
- **Frequency:** Daily
- **Purpose:** Indicates claim volume relative to the policy portfolio. Policy count is used as an exposure proxy because exposure dates are not available.
- **Current Value:** 17.87 claims per 100 policies
- **Last Updated:** 04 Dec 2026

## KPI-007 — Claims Severity

- **Definition:** Average amount requested per recorded claim.
- **Category:** Claims & Risk Analytics
- **Owner:** Claims / Risk
- **Formula:** `AVG(claim_amount)`
- **Source:** `claims`
- **Source View:** Not materialized (SQL query asset)
- **Frequency:** Daily
- **Purpose:** Measures the average size of reported claims, independent of settlement status.
- **Current Value:** 3,206.91
- **Last Updated:** 04 Dec 2026

## KPI-008 — Policies per Customer

- **Definition:** Average number of policies held by customers with at least one policy.
- **Category:** Customer Analytics
- **Owner:** Customer Analytics
- **Formula:** Average of policy counts grouped by `customer_id`
- **Source:** `policies`
- **Source View:** Not materialized (SQL query asset)
- **Frequency:** Daily
- **Purpose:** Measures policy holding depth among policyholders.
- **Current Value:** 1.23 policies per policyholder
- **Last Updated:** 04 Dec 2026

## KPI-009 — Premium by Region

- **Definition:** Sum of annual policy premiums grouped by customer region.
- **Category:** Premium Analytics
- **Owner:** Finance / Operations
- **Formula:** `SUM(annual_premium)` grouped by `customer_region`
- **Source:** `policies`
- **Source View:** `view_premium_by_region`
- **Frequency:** Daily
- **Purpose:** Compares annualized policy premium amounts by region; this is not premium collected.
- **Current Value:** Northern 312,767.52; Central 309,301.13; Western 300,161.36; Eastern 277,564.24
- **Last Updated:** 04 Dec 2026

## KPI-010 — Premium by Product

- **Definition:** Average annual premium and policy count grouped by product.
- **Category:** Product Analytics
- **Owner:** Product Analytics
- **Formula:** `AVG(annual_premium)` and `COUNT(*)` grouped by `product_name`
- **Source:** `policies`
- **Source View:** `view_premium_by_product`
- **Frequency:** Daily
- **Purpose:** Compares premium levels and policy volumes across products.
- **Current Value:** Medical Cover 1,432.17; Savings Protection 1,180.20; Family Protection 1,054.57; Life Protection 769.10; Personal Accident 415.72 (average annual premium)
- **Last Updated:** 04 Dec 2026

## KPI-011 — Total Claims

- **Definition:** Total number of recorded claims.
- **Owner:** Claims
- **Formula:** `COUNT(*)`
- **Source:** `claims`
- **Source View:** `view_total_claims`
- **Frequency:** Daily
- **Purpose:** Measures overall claim volume.
- **Current Value:** 220 claims
- **Last Updated:** 04 Dec 2026

## KPI-012 — Total Claim Amount

- **Definition:** Sum of amounts requested across recorded claims.
- **Owner:** Claims
- **Formula:** `SUM(claim_amount)`
- **Source:** `claims`
- **Source View:** Not materialized (SQL query asset)
- **Frequency:** Daily
- **Purpose:** Measures the aggregate amount claimed, regardless of status.
- **Current Value:** 705,520.14
- **Last Updated:** 04 Dec 2026

## KPI-013 — Total Claims Paid

- **Definition:** Sum of values in the generated claims `amount_paid` field.
- **Owner:** Finance / Claims
- **Formula:** `SUM(amount_paid)`
- **Source:** `claims`
- **Source View:** Not materialized (SQL query asset)
- **Frequency:** Daily
- **Purpose:** Measures claims amounts recorded as paid. The current generator includes both Paid and Approved claim statuses in this field.
- **Current Value:** 506,825.10
- **Last Updated:** 04 Dec 2026

## KPI-014 — Claim Status Breakdown

- **Definition:** Count of claims grouped by processing status.
- **Owner:** Claims
- **Formula:** `COUNT(*)` grouped by `claim_status`
- **Source:** `claims`
- **Source View:** `view_claim_status`
- **Frequency:** Daily
- **Purpose:** Shows the distribution of claims by status.
- **Current Value:** Paid 108; Approved 56; Pending 40; Declined 16
- **Last Updated:** 04 Dec 2026

## KPI-015 — Claims by Category

- **Definition:** Count of claims grouped by product category.
- **Owner:** Claims / Product Analytics
- **Formula:** `COUNT(*)` grouped by `claim_category`
- **Source:** `claims`
- **Source View:** `view_claims_by_category`
- **Frequency:** Daily
- **Purpose:** Compares claim volume across product categories.
- **Current Value:** Medical 91; Accident 57; Life 47; Savings 25
- **Last Updated:** 04 Dec 2026

## KPI-016 — Loss Ratio by Product Category

- **Definition:** Recorded claims amount as a percentage of collected premium, grouped by product category.
- **Owner:** Finance / Claims
- **Formula:** `SUM(amount_paid) / SUM(premium_payments.paid_amount) * 100` by category
- **Source:** `claims`, `policies`, `premium_payments`
- **Source View:** `view_loss_ratio_by_category`
- **Frequency:** Daily
- **Purpose:** Compares claims cost against collected premium by category. The numerator includes both Paid and Approved claim statuses under the current generation logic.
- **Current Value:** Accident 150.55%; Medical 69.89%; Life 31.04%; Savings 20.02%
- **Last Updated:** 04 Dec 2026

## KPI-017 — Claims Frequency by Product Category

- **Definition:** Number of claims per 100 policies, grouped by product category.
- **Owner:** Claims / Risk
- **Formula:** `COUNT(claims) / COUNT(policies) * 100` by category
- **Source:** `claims`, `policies`
- **Source View:** Not materialized (SQL query asset)
- **Frequency:** Daily
- **Purpose:** Compares claim frequency across product categories using policy count as an exposure proxy.
- **Current Value:** Medical 35.97; Accident 24.15; Savings 10.59; Life 9.29 claims per 100 policies
- **Last Updated:** 04 Dec 2026

## KPI-018 — Claims Severity by Product Category

- **Definition:** Average amount requested per claim, grouped by product category.
- **Owner:** Claims / Risk
- **Formula:** `AVG(claim_amount)` by `claim_category`
- **Source:** `claims`
- **Source View:** Not materialized (SQL query asset)
- **Frequency:** Daily
- **Purpose:** Compares average reported claim size across categories.
- **Current Value:** Medical 3,342.26; Life 3,278.83; Accident 3,185.02; Savings 2,628.93
- **Last Updated:** 04 Dec 2026

## KPI-019 — Missed Payment Rate

- **Definition:** Percentage of premium payment records marked Missed.
- **Owner:** Finance
- **Formula:** `Count(Missed payments) / Count(all premium payments) * 100`
- **Source:** `premium_payments`
- **Source View:** Not materialized (SQL query asset)
- **Frequency:** Daily
- **Purpose:** Measures the share of scheduled payment records not received.
- **Current Value:** 13.94%
- **Last Updated:** 04 Dec 2026

## KPI-020 — Paid Payment Rate

- **Definition:** Percentage of premium payment records marked Paid.
- **Owner:** Finance
- **Formula:** `Count(Paid payments) / Count(all premium payments) * 100`
- **Source:** `premium_payments`
- **Source View:** Not materialized (SQL query asset)
- **Frequency:** Daily
- **Purpose:** Measures the share of scheduled payment records recorded as paid.
- **Current Value:** 86.06%
- **Last Updated:** 04 Dec 2026

## Monthly trend views

These views support the dashboard's monthly trend charts and use the scheduled
or event date rather than the ETL load date:

| View | Definition | Owner |
|---|---|---|
| `monthly_premium_summary` | Sum of premium due and premium collected, grouped by the payment `due_date` month. | Finance |
| `monthly_collection_rate` | Premium collected divided by premium due, expressed as a percentage and grouped by `due_date` month. Missed payments remain in the denominator. | Finance |
| `monthly_claim_summary` | Claim count and claim amounts, grouped by the claim `claim_date` month. | Claims |

These are monthly activity measures; they should not be interpreted as
year-to-date totals or policy-status snapshots. The dashboard aligns the claims
trend to the premium month calendar and displays zero for months with no claims.

## Behavior-driven lapse model

The model in `models/lapse_prediction.py` uses first-six-month policy,
customer, affordability, and payment-history features to predict whether a
Monthly or Quarterly policy's next-six-month payment compliance falls below
60%. Annual-payment policies are excluded because they do not have scheduled
payment opportunities in both six-month windows. The script reports both a
stratified holdout evaluation and five-fold cross-validation; the dashboard
uses the cross-validated metrics and out-of-fold policy probabilities.
The dashboard validates output availability, schema, and values; it does not
compare filesystem modification timestamps for freshness. Region is reported
for subgroup evaluation, not used as a predictor.

Policy `risk_score` and `risk_band` values are generated by explicit synthetic
rules; they are not trained probabilities. The score includes a transparent
regional adjustment, while region remains excluded from payment outcomes and
predictive model inputs. The dashboard's high-lapse-probability count uses an
80% model-score threshold; its Critical risk-band count is rule-based. The
Risk Segmentation Centre uses probability bands as a baseline and can escalate
policies using payment compliance, missed payments, and premium burden. Its
counts are policy-level and its retention actions are recommendations for
human review. Retention Intelligence reports the sum of annual premiums on
High and Critical Risk policies as premium exposure in source units; this is
not expected savings. All model and risk outputs are for portfolio-learning
demonstrations only, not real customer decisions.

## Customer value intelligence

Customer CLV is the sum of annual premium multiplied by customer tenure across
the customer's scored Monthly and Quarterly policies. Platinum, Gold, Silver,
and Bronze bands use the 90th, 70th, and 40th percentile CLV cutoffs; equal
values stay in the same band, so segment sizes can differ from their nominal
10/20/30/40% shares. Future portfolio value applies illustrative multipliers
of 1.0, 0.8, 0.5, and 0.25 to Low, Medium, High, and Critical policy risk.
Risk-adjusted value at risk sums future portfolio value for customers whose
highest scored-policy risk is High or Critical. These values are source-unit
proxies, not discounted cash flow, expected savings, or calibrated forecasts.
