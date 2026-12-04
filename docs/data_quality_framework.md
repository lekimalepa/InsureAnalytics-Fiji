# InsureAnalytics Fiji Data Quality Framework

## Quality score

The dashboard score is the unweighted percentage of configured data quality
checks that pass:

`passed checks / total configured checks * 100`

Each check contributes equally, regardless of the number of records it scans.
The score is a rule pass rate, not a percentage of records that are error-free.
A check on an empty table fails because no records were available to validate.

## Quality dimensions and checks

| Dimension | Checks |
|---|---|
| Completeness | Required values are populated for customers, products, policies, payments, and claims. `payment_date` is excluded because it is intentionally null for missed payments; `due_date` and `claim_date` are required. |
| Uniqueness | Customer, product, policy, payment, and claim identifiers have no duplicate rows. |
| Validity | Customer age, tenure, income fields, and region; product and policy categories; policy and payment statuses and frequencies; payment counts, compliance, affordability ratio, risk score/band, non-negative amounts, payment date/status consistency, and claim statuses, dates, and amounts follow documented domains. |
| Consistency | Policy-to-customer and policy-to-product references and denormalized attributes agree; stored first-six-month payment features match payment history; risk scores match the documented factors; eligible Monthly and Quarterly statuses match follow-up compliance bands; payment and claim references are valid. |
| Timeliness | The latest successful ETL load is no more than 24 hours old. |

The checks are defined in the governed SQLite view
`view_data_quality_checks`. The current view contains 23 checks, including
separate checks for orphan payment references, risk-score rules, and
behavior-derived policy outcomes. Annual policies are excluded from the
six-month-forward model because their schedule has no payment opportunity in
both six-month windows. Results are descriptive validation signals; passing
these rules does not certify data as accurate against external business
records.
