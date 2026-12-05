# InsureAnalytics Fiji Data Dictionary

This dictionary describes fields generated in the synthetic CSV datasets and
the ETL metadata table maintained in SQLite. Amounts are numeric monetary
values; the source data does not include a currency code.

## Customers

| Field | Definition | Domain / notes |
|---|---|---|
| `customer_id` | Unique customer identifier. | Primary key. |
| `first_name` | Customer's first name. |  |
| `last_name` | Customer's last name. |  |
| `age` | Customer's age in years. | Generated from 18 to 80. |
| `gender` | Customer's recorded gender. | `Male` or `Female` in the synthetic data. |
| `region` | Fiji region associated with the customer. | Central, Western, Northern, or Eastern. |
| `district` | District or locality associated with the customer. | Selected from the customer's region. |
| `customer_since` | Date the customer relationship began. | Generated within the past 10 years. |
| `customer_tenure_years` | Time since the customer relationship began. | Rounded to two decimal places at generation time. |
| `income_band` | Synthetic customer income segment. | Low, Medium, High, or Premium; generated with respective weights of 45%, 35%, 15%, and 5%. |
| `estimated_annual_income` | Synthetic annual income estimate. | Fixed at 15,000 for Low, 35,000 for Medium, 75,000 for High, and 120,000 for Premium; no currency code is supplied. |

## Products

| Field | Definition | Domain / notes |
|---|---|---|
| `product_id` | Unique product identifier. | Primary key. |
| `product_name` | Product's display name. |  |
| `product_category` | Product's business category. | Life, Medical, Accident, or Savings. |
| `annual_base_premium` | Product's base annual premium. | Numeric monetary value. |

## Policies

| Field | Definition | Domain / notes |
|---|---|---|
| `policy_id` | Unique policy identifier. | Primary key. |
| `customer_id` | Customer who owns the policy. | References `customers.customer_id`. |
| `product_id` | Product associated with the policy. | References `products.product_id`. |
| `product_name` | Product name stored on the policy. |  |
| `product_category` | Product category stored on the policy. | Used to group policies and claims. |
| `payment_frequency` | Scheduled premium payment frequency. | Monthly, Quarterly, or Annually. |
| `annual_premium` | Annual premium amount for the policy. | Numeric monetary value. |
| `premium_income_ratio` | Annual premium divided by estimated annual customer income. | Rounded to four decimal places; synthetic affordability indicator. |
| `history_due_payments` | Scheduled payments in the first six months of the 12-month observation window. | Annual policies have one observed payment in this period. |
| `paid_payments` | Payments recorded as paid in the first six months. | Used as a historical model feature. |
| `missed_payments` | Payments recorded as missed in the first six months. | Used as a historical model feature. |
| `payment_compliance_rate` | Paid payments divided by payments due in the first six months. | Rounded to four decimal places; used as a historical model feature. |
| `risk_score` | Rule-based synthetic policy risk score. | Integer from 0 to 100; age under 30 adds 10, premium-income ratio over 8% adds 30, Monthly frequency adds 15, each missed payment in the first six months adds 12, and tenure under two years adds 15. The subtotal is multiplied by the region factor (Central 1.00, Western 1.10, Northern 1.15, Eastern 1.20), truncated to an integer, and capped at 100. It is not a trained probability. |
| `risk_band` | Risk segment derived from `risk_score`. | Low (0-30), Medium (31-60), High (61-80), or Critical (81-100). |
| `policy_status` | Generated policy outcome. | Active (compliance at least 95%), At Risk (at least 80% and below 95%), Watch (at least 60% and below 80%), or Lapsed (below 60%). Monthly and Quarterly status uses follow-up compliance; annual status uses its full observed payment window. Annual policies are excluded from model training. |
| `customer_region` | Region associated with the policy's customer. | Matches the customer's `region`. |

The observation cutoff is six months after the earliest payment due date.
Customer region is retained for reporting and model subgroup evaluation. Its
synthetic factor affects only the rule-based risk score; it does not affect
payment outcomes or model inputs.

## Premium Payments

| Field | Definition | Domain / notes |
|---|---|---|
| `payment_id` | Unique premium payment record identifier. | Primary key. |
| `policy_id` | Policy associated with the payment. | References `policies.policy_id`. |
| `customer_id` | Customer associated with the payment. | References `customers.customer_id`. |
| `payment_frequency` | Payment schedule for the policy. | Monthly, Quarterly, or Annually. |
| `due_amount` | Amount due for this payment period. | Numeric monetary value. |
| `paid_amount` | Amount recorded as received for this payment. | Zero when status is `Missed`. |
| `payment_status` | Outcome recorded for the payment. | Paid or Missed. |
| `due_date` | Scheduled date for the payment period. | Present for Paid and Missed records; used for monthly premium and collection trends. |
| `payment_date` | Date payment was recorded. | Null for Missed payments in generated data; Paid dates are within seven days after the due date. |

Payment outcomes are simulated with probabilities based on age, synthetic
affordability, customer tenure, and product category. Each prior missed
payment adds 12 percentage points to the next scheduled payment's miss
probability, up to 85%. Regional factors are deliberately excluded.

## Predictive outputs

The lapse model exports cross-validated metrics to
`data\synthetic\lapse_model_metrics.json` and out-of-fold policy scores to
`data\synthetic\lapse_predictions.csv`. The prediction file includes:

| Field | Definition | Domain / notes |
|---|---|---|
| `lapse_probability` | Out-of-fold probability of a lapse in the follow-up period. | Between 0 and 1; each policy is excluded from the model fold used to score it. |
| `annual_premium` | Annual premium amount for the scored policy. | Numeric source units; no currency code is provided. |
| `payment_compliance_rate` | Historical first-six-month payment compliance for the scored policy. | Between 0 and 1. |
| `risk_segment` | Retention segment combining the probability band with behavioral escalators. | Probability bands set the baseline: below 30%, 30%-<60%, 60%-<80%, and 80% or above. Two or more missed payments with premium burden above 8% escalates to High Risk; compliance below 70% with two or more missed payments escalates to Critical Risk; any missed payment or compliance at or below 95% escalates to at least Medium Risk. |
| `recommended_action` | Suggested retention follow-up mapped from `risk_segment`. | Critical Risk: Immediate Contact; High Risk: Advisor Review; Medium Risk: Reminder Campaign; Low Risk or an unknown segment: Standard Servicing. |

Dashboard segment counts are policy counts. The `risk_segment` retention
framework is separate from the rule-based `risk_band` generated from
`risk_score`. Premium at risk is the sum of `annual_premium` for High and
Critical Risk policies; it is gross premium exposure, not expected savings.
Outputs are synthetic and are not calibrated for real-customer decisions.

## Claims

| Field | Definition | Domain / notes |
|---|---|---|
| `claim_id` | Unique claim identifier. | Primary key. |
| `claim_date` | Date the synthetic claim event occurred. | Generated within the same 12-month observation window as payment due dates. |
| `policy_id` | Policy associated with the claim. | References `policies.policy_id`. |
| `customer_id` | Customer associated with the claim. | References `customers.customer_id`. |
| `claim_category` | Product category associated with the claim. | Copied from the policy's `product_category`. |
| `claim_amount` | Amount requested for the claim. | Numeric monetary value. |
| `claim_status` | Generated claim processing status. | Paid, Approved, Pending, or Declined. |
| `amount_paid` | Amount populated in the generated paid-amount field. | Currently equals `claim_amount` for Paid and Approved statuses, and zero otherwise. Approved claims are therefore included in paid-amount KPIs. |

## ETL Log

| Field | Definition | Domain / notes |
|---|---|---|
| `load_id` | Unique identifier for a database load. | Automatically incremented primary key. |
| `load_timestamp` | Local timestamp recorded when a successful database load completes. | ISO 8601 text with the local UTC offset; one row per successful loader run. |
| `customers_loaded` | Number of customer records loaded in the run. | Existing audit entries created before this field was added may be null. |
| `policies_loaded` | Number of policy records loaded in the run. | Existing audit entries created before this field was added may be null. |
| `payments_loaded` | Number of premium payment records loaded in the run. | Existing audit entries created before this field was added may be null. |
| `claims_loaded` | Number of claim records loaded in the run. | Existing audit entries created before this field was added may be null. |
