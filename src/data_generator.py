from pathlib import Path
import random

import numpy as np
import pandas as pd
from faker import Faker

SEED = 42

NUMBER_OF_CUSTOMERS = 1000

random.seed(SEED)
np.random.seed(SEED)

fake = Faker()
Faker.seed(SEED)

PROJECT_ROOT = Path(__file__).resolve().parent.parent

OUTPUT_DIR = PROJECT_ROOT / "data" / "synthetic"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

FIJI_REGIONS = {
    "Central": ["Suva", "Nausori", "Nasinu", "Lami"],
    "Western": ["Nadi", "Lautoka", "Ba", "Sigatoka"],
    "Northern": ["Labasa", "Savusavu", "Seaqaqa"],
    "Eastern": ["Levuka", "Taveuni", "Koro"]
}


PRODUCTS = [
    {
        "product_id": "PRD001",
        "product_name": "Life Protection",
        "product_category": "Life",
        "annual_base_premium": 650
    },
    {
        "product_id": "PRD002",
        "product_name": "Family Protection",
        "product_category": "Life",
        "annual_base_premium": 900
    },
    {
        "product_id": "PRD003",
        "product_name": "Medical Cover",
        "product_category": "Medical",
        "annual_base_premium": 1200
    },
    {
        "product_id": "PRD004",
        "product_name": "Personal Accident",
        "product_category": "Accident",
        "annual_base_premium": 350
    },
    {
        "product_id": "PRD005",
        "product_name": "Savings Protection",
        "product_category": "Savings",
        "annual_base_premium": 1000
    }
]


ESTIMATED_INCOME_BY_BAND = {
    "Low": 15000,
    "Medium": 35000,
    "High": 75000,
    "Premium": 120000,
}
INCOME_BAND_WEIGHTS = [0.45, 0.35, 0.15, 0.05]

PRODUCT_MISS_PROBABILITY_ADJUSTMENT = {
    "Life": 0.0,
    "Medical": 0.03,
    "Accident": 0.05,
    "Savings": -0.02,
}

REGIONAL_RISK_FACTORS = {
    "Central": 1.00,
    "Western": 1.10,
    "Northern": 1.15,
    "Eastern": 1.20,
}

LAPSE_COMPLIANCE_THRESHOLD = 0.60
BASE_MISS_PROBABILITY = 0.04
PRIOR_MISSED_PAYMENT_ADJUSTMENT = 0.12
MAX_MISSED_PAYMENT_PROBABILITY = 0.85


def generate_customers(num_customers):

    customers = []
    today = pd.Timestamp.today().date()

    for i in range(1, num_customers + 1):

        region = random.choice(
            list(FIJI_REGIONS.keys())
        )

        district = random.choice(
            FIJI_REGIONS[region]
        )

        age = random.randint(18, 80)
        income_band = random.choices(
            list(ESTIMATED_INCOME_BY_BAND),
            weights=INCOME_BAND_WEIGHTS,
            k=1,
        )[0]
        estimated_annual_income = ESTIMATED_INCOME_BY_BAND[income_band]
        customer_since = fake.date_between(
            start_date="-10y",
            end_date="today",
        )

        customers.append(
            {
                "customer_id": f"CUST{i:06d}",
                "first_name": fake.first_name(),
                "last_name": fake.last_name(),
                "age": age,
                "gender": random.choice(
                    ["Male", "Female"]
                ),
                "region": region,
                "district": district,
                "customer_since": customer_since,
                "customer_tenure_years": round(
                    (today - customer_since).days / 365.25,
                    2,
                ),
                "income_band": income_band,
                "estimated_annual_income": estimated_annual_income,
            }
        )

    return pd.DataFrame(customers)

def generate_products():

    return pd.DataFrame(PRODUCTS)

def generate_policies(
    customers_df,
    products_df
):

    policies = []

    policy_counter = 1

    for _, customer in customers_df.iterrows():

        num_policies = np.random.choice(
            [1, 2, 3],
            p=[0.80, 0.17, 0.03]
        )

        for _ in range(num_policies):

            product = products_df.sample(
                1
            ).iloc[0]

            age_factor = (
                1
                + max(customer["age"] - 35, 0)
                * 0.01
            )

            annual_premium = (
                product["annual_base_premium"]
                * age_factor
                * np.random.uniform(
                    0.90,
                    1.15
                )
            )

            policy = {
                "policy_id":
                    f"POL{policy_counter:07d}",
                "customer_id":
                    customer["customer_id"],
                "product_id":
                    product["product_id"],
                "product_name":
                    product["product_name"],
                "product_category":
                    product["product_category"],
                "payment_frequency":
                    np.random.choice(
                        [
                            "Monthly",
                            "Quarterly",
                            "Annually"
                        ],
                        p=[0.65, 0.20, 0.15]
                    ),
                "annual_premium":
                    round(annual_premium, 2),
                "premium_income_ratio":
                    round(
                        annual_premium
                        / customer["estimated_annual_income"],
                        4,
                    ),
                "customer_region":
                    customer["region"]
            }

            policies.append(policy)

            policy_counter += 1

    return pd.DataFrame(policies)


def calculate_miss_probability(policy, customer, prior_missed_payments=0):
    probability = BASE_MISS_PROBABILITY

    if customer["age"] < 30:
        probability += 0.04

    if policy["premium_income_ratio"] > 0.08:
        probability += 0.20
    elif policy["premium_income_ratio"] > 0.05:
        probability += 0.12
    elif policy["premium_income_ratio"] > 0.02:
        probability += 0.05

    if customer["customer_tenure_years"] < 1:
        probability += 0.05
    elif customer["customer_tenure_years"] < 3:
        probability += 0.02

    probability += PRODUCT_MISS_PROBABILITY_ADJUSTMENT[
        policy["product_category"]
    ]
    probability += prior_missed_payments * PRIOR_MISSED_PAYMENT_ADJUSTMENT

    return min(max(probability, 0.02), MAX_MISSED_PAYMENT_PROBABILITY)


def generate_payments(policies_df, customers_df):

    payments = []

    payment_counter = 1

    today = pd.Timestamp.today().normalize()
    customers_by_id = customers_df.set_index("customer_id").to_dict("index")

    for _, policy in policies_df.iterrows():

        frequency = policy["payment_frequency"]
        customer = customers_by_id[policy["customer_id"]]
        prior_missed_payments = 0

        if frequency == "Monthly":
            periods = 12
        elif frequency == "Quarterly":
            periods = 4
        else:
            periods = 1

        months_per_period = 12 // periods

        for period_index in range(periods):
            miss_probability = calculate_miss_probability(
                policy,
                customer,
                prior_missed_payments,
            )
            due_date_timestamp = today - pd.DateOffset(
                months=12 - period_index * months_per_period
            )
            due_date = due_date_timestamp.date()

            due_amount = round(
                policy["annual_premium"] / periods,
                2
            )

            status = (
                "Missed"
                if np.random.random() < miss_probability
                else "Paid"
            )

            if status == "Paid":
                paid_amount = due_amount

                payment_date = (
                    due_date_timestamp
                    + pd.Timedelta(days=random.randint(0, 7))
                ).date()

            else:
                paid_amount = 0
                payment_date = None
                prior_missed_payments += 1

            payments.append(
                {
                    "payment_id":
                        f"PAY{payment_counter:08d}",
                    "policy_id":
                        policy["policy_id"],
                    "customer_id":
                        policy["customer_id"],
                    "payment_frequency":
                        frequency,
                    "due_date":
                        due_date,
                    "due_amount":
                        due_amount,
                    "paid_amount":
                        paid_amount,
                    "payment_status":
                        status,
                    "payment_date":
                        payment_date
                }
            )

            payment_counter += 1

    return pd.DataFrame(payments)


def summarize_payment_period(payments_df):

    period_summary = (
        payments_df.assign(
            paid_payments=payments_df["payment_status"].eq("Paid").astype(int),
            missed_payments=payments_df["payment_status"].eq("Missed").astype(int),
        )
        .groupby("policy_id", as_index=False)
        .agg(
            due_payments=("payment_id", "count"),
            paid_payments=("paid_payments", "sum"),
            missed_payments=("missed_payments", "sum"),
        )
    )
    period_summary["payment_compliance_rate"] = (
        period_summary["paid_payments"] / period_summary["due_payments"]
    ).round(4)
    return period_summary


def calculate_risk_score(
    age,
    customer_tenure_years,
    premium_income_ratio,
    payment_frequency,
    missed_payments,
    region,
):
    risk_score = 0

    if age < 30:
        risk_score += 10
    if premium_income_ratio > 0.08:
        risk_score += 30
    if payment_frequency == "Monthly":
        risk_score += 15
    risk_score += missed_payments * 12
    if customer_tenure_years < 2:
        risk_score += 15

    regional_factor = REGIONAL_RISK_FACTORS[region]
    return min(int(risk_score * regional_factor), 100)


def risk_band_from_score(risk_score):
    if risk_score <= 30:
        return "Low"
    if risk_score <= 60:
        return "Medium"
    if risk_score <= 80:
        return "High"
    return "Critical"


def status_from_compliance(compliance_rate):
    if compliance_rate >= 0.95:
        return "Active"
    if compliance_rate >= 0.80:
        return "At Risk"
    if compliance_rate >= LAPSE_COMPLIANCE_THRESHOLD:
        return "Watch"
    return "Lapsed"


def assign_policy_outcomes(policies_df, payments_df, customers_df):

    payment_dates = pd.to_datetime(payments_df["due_date"])
    observation_start = payment_dates.min()
    followup_start = observation_start + pd.DateOffset(months=6)

    history_summary = summarize_payment_period(
        payments_df.loc[payment_dates < followup_start]
    ).rename(
        columns={
            "due_payments": "history_due_payments",
        }
    )
    followup_summary = summarize_payment_period(
        payments_df.loc[payment_dates >= followup_start]
    ).set_index("policy_id")
    full_history_summary = summarize_payment_period(payments_df).set_index(
        "policy_id"
    )

    outcomes = policies_df.merge(
        history_summary,
        on="policy_id",
        how="left",
        validate="one_to_one",
    )
    customers_by_id = customers_df.set_index("customer_id")

    policy_statuses = []
    risk_scores = []
    for policy in outcomes.itertuples(index=False):
        if policy.payment_frequency == "Annually":
            compliance_rate = full_history_summary.loc[
                policy.policy_id,
                "payment_compliance_rate",
            ]
        else:
            compliance_rate = followup_summary.loc[
                policy.policy_id,
                "payment_compliance_rate",
            ]

        policy_statuses.append(status_from_compliance(compliance_rate))

        customer = customers_by_id.loc[policy.customer_id]
        risk_scores.append(
            calculate_risk_score(
                age=customer["age"],
                customer_tenure_years=customer["customer_tenure_years"],
                premium_income_ratio=policy.premium_income_ratio,
                payment_frequency=policy.payment_frequency,
                missed_payments=policy.missed_payments,
                region=policy.customer_region,
            )
        )

    outcomes["policy_status"] = policy_statuses
    outcomes["risk_score"] = risk_scores
    outcomes["risk_band"] = outcomes["risk_score"].map(risk_band_from_score)
    return outcomes


def generate_claims(policies_df):

    claims = []

    claim_counter = 1
    today = pd.Timestamp.today().normalize()
    claim_period_start = today - pd.DateOffset(months=12)
    claim_period_end = today - pd.DateOffset(months=1)
    claim_period_days = (claim_period_end - claim_period_start).days

    for _, policy in policies_df.iterrows():

        category = policy["product_category"]

        if category == "Medical":
            claim_probability = 0.35

        elif category == "Accident":
            claim_probability = 0.25

        else:
            claim_probability = 0.10

        has_claim = np.random.choice(
            [True, False],
            p=[claim_probability, 1 - claim_probability]
        )

        if has_claim:

            claim_amount = round(
                np.random.gamma(
                    shape=2,
                    scale=1500
                ),
                2
            )

            claim_status = np.random.choice(
                [
                    "Paid",
                    "Approved",
                    "Pending",
                    "Declined"
                ],
                p=[0.50, 0.20, 0.20, 0.10]
            )

            if claim_status in ["Paid", "Approved"]:
                amount_paid = claim_amount
            else:
                amount_paid = 0

            claim_date = (
                claim_period_start
                + pd.Timedelta(days=random.randint(0, claim_period_days))
            ).date()

            claims.append(
                {
                    "claim_id":
                        f"CLM{claim_counter:07d}",
                    "claim_date":
                        claim_date,
                    "policy_id":
                        policy["policy_id"],
                    "customer_id":
                        policy["customer_id"],
                    "claim_category":
                        category,
                    "claim_amount":
                        claim_amount,
                    "claim_status":
                        claim_status,
                    "amount_paid":
                        amount_paid
                }
            )

            claim_counter += 1

    return pd.DataFrame(claims)


def main():

    print("=" * 60)
    print("INSUREANALYTICS FIJI")
    print("=" * 60)

    print("\nGenerating customers...")
    customers_df = generate_customers(
        NUMBER_OF_CUSTOMERS
    )

    print("Generating products...")
    products_df = generate_products()

    print("Generating policies...")
    policies_df = generate_policies(
        customers_df,
        products_df
    )

    print("Generating payments...")
    payments_df = generate_payments(
        policies_df,
        customers_df,
    )

    policies_df = assign_policy_outcomes(
        policies_df,
        payments_df,
        customers_df,
    )

    print("Generating claims...")
    claims_df = generate_claims(policies_df)

    customers_df.to_csv(
        OUTPUT_DIR / "customers.csv",
        index=False
    )

    products_df.to_csv(
        OUTPUT_DIR / "products.csv",
        index=False
    )

    policies_df.to_csv(
        OUTPUT_DIR / "policies.csv",
        index=False
    )

    payments_df.to_csv(
        OUTPUT_DIR / "premium_payments.csv",
        index=False
    )

    claims_df.to_csv(
        OUTPUT_DIR / "claims.csv",
        index=False
    )

    print("\nDATASETS CREATED")

    print(
        f"Customers: {len(customers_df):,}"
    )

    print(
        f"Products: {len(products_df):,}"
    )

    print(
        f"Policies: {len(policies_df):,}"
    )

    print(
        f"Payments: {len(payments_df):,}"
    )

    print(
        f"Claims: {len(claims_df):,}"
    )

    print("\nPolicy Status:")

    print(
        policies_df[
            "policy_status"
        ].value_counts()
    )


if __name__ == "__main__":
    main()