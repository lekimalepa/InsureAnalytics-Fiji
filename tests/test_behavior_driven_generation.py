import random
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd
from pandas.testing import assert_frame_equal

from faker import Faker

from src.data_generator import (
    ESTIMATED_INCOME_BY_BAND,
    assign_policy_outcomes,
    calculate_miss_probability,
    calculate_risk_score,
    generate_customers,
    generate_payments,
    risk_band_from_score,
    status_from_compliance,
)


class BehaviorDrivenGenerationTests(unittest.TestCase):
    def test_policy_status_uses_followup_behavior_and_annual_history(self):
        policy_scenarios = [
            ("POL-ACTIVE", "Monthly", 6),
            ("POL-AT-RISK", "Monthly", 5),
            ("POL-WATCH", "Monthly", 4),
            ("POL-LAPSED", "Monthly", 3),
            ("POL-ANNUAL", "Annually", 1),
        ]
        policies = pd.DataFrame(
            [
                {
                    "policy_id": policy_id,
                    "customer_id": "CUST-1",
                    "payment_frequency": frequency,
                    "premium_income_ratio": 0.09,
                    "customer_region": "Central",
                }
                for policy_id, frequency, _ in policy_scenarios
            ]
        )
        customers = pd.DataFrame(
            [
                {
                    "customer_id": "CUST-1",
                    "age": 25,
                    "customer_tenure_years": 1.0,
                }
            ]
        )

        payments = []
        due_dates = pd.date_range("2024-01-01", periods=12, freq="MS")
        for policy_id, frequency, followup_paid_count in policy_scenarios:
            periods = 1 if frequency == "Annually" else len(due_dates)
            for index, due_date in enumerate(due_dates[:periods]):
                is_paid = (
                    index < 6
                    if frequency != "Annually"
                    else True
                )
                if index >= 6:
                    is_paid = index - 6 < followup_paid_count
                if policy_id == "POL-CANCELLED":
                    is_paid = True
                if frequency == "Annually":
                    is_paid = True
                payments.append(
                    {
                        "payment_id": f"{policy_id}-{index}",
                        "policy_id": policy_id,
                        "due_date": due_date,
                        "payment_status": "Paid" if is_paid else "Missed",
                    }
                )

        with patch("src.data_generator.np.random.random") as random_status:
            outcomes = assign_policy_outcomes(
                policies,
                pd.DataFrame(payments),
                customers,
            ).set_index("policy_id")
        random_status.assert_not_called()

        self.assertEqual(outcomes.loc["POL-ACTIVE", "policy_status"], "Active")
        self.assertEqual(outcomes.loc["POL-AT-RISK", "policy_status"], "At Risk")
        self.assertEqual(outcomes.loc["POL-WATCH", "policy_status"], "Watch")
        self.assertEqual(outcomes.loc["POL-LAPSED", "policy_status"], "Lapsed")
        self.assertEqual(outcomes.loc["POL-ANNUAL", "policy_status"], "Active")
        self.assertEqual(outcomes.loc["POL-LAPSED", "missed_payments"], 0)

    def test_compliance_threshold_boundaries(self):
        self.assertEqual(status_from_compliance(0.95), "Active")
        self.assertEqual(status_from_compliance(0.9499), "At Risk")
        self.assertEqual(status_from_compliance(0.80), "At Risk")
        self.assertEqual(status_from_compliance(0.7999), "Watch")
        self.assertEqual(status_from_compliance(0.60), "Watch")
        self.assertEqual(status_from_compliance(0.5999), "Lapsed")

    def test_risk_band_threshold_boundaries(self):
        self.assertEqual(risk_band_from_score(30), "Low")
        self.assertEqual(risk_band_from_score(31), "Medium")
        self.assertEqual(risk_band_from_score(60), "Medium")
        self.assertEqual(risk_band_from_score(61), "High")
        self.assertEqual(risk_band_from_score(80), "High")
        self.assertEqual(risk_band_from_score(81), "Critical")

    def test_income_bands_use_fixed_estimates(self):
        random.seed(42)
        Faker.seed(42)
        customers = generate_customers(1000)

        observed_values = (
            customers.groupby("income_band")["estimated_annual_income"]
            .unique()
            .to_dict()
        )
        self.assertEqual(set(observed_values), set(ESTIMATED_INCOME_BY_BAND))
        for band, estimate in ESTIMATED_INCOME_BY_BAND.items():
            self.assertListEqual(observed_values[band].tolist(), [estimate])

    def test_prior_misses_increase_later_miss_probability(self):
        policy = {
            "premium_income_ratio": 0.03,
            "product_category": "Life",
        }
        customer = {
            "age": 25,
            "customer_tenure_years": 0.5,
        }

        probabilities = [
            calculate_miss_probability(policy, customer, prior_missed_payments)
            for prior_missed_payments in (0, 1, 2, 20)
        ]

        for actual, expected in zip(probabilities[:3], [0.18, 0.30, 0.42]):
            self.assertAlmostEqual(actual, expected)
        self.assertEqual(probabilities[3], 0.85)

    def test_region_adjusts_only_rule_based_risk_score(self):
        central_score = calculate_risk_score(
            age=30,
            customer_tenure_years=2,
            premium_income_ratio=0.09,
            payment_frequency="Monthly",
            missed_payments=0,
            region="Central",
        )
        eastern_score = calculate_risk_score(
            age=30,
            customer_tenure_years=2,
            premium_income_ratio=0.09,
            payment_frequency="Monthly",
            missed_payments=0,
            region="Eastern",
        )

        self.assertEqual(central_score, 45)
        self.assertEqual(eastern_score, 54)

    def test_generated_payments_do_not_depend_on_region(self):
        policies = pd.DataFrame(
            [
                {
                    "policy_id": "POL-1",
                    "customer_id": "CUST-1",
                    "payment_frequency": "Monthly",
                    "annual_premium": 1200.0,
                    "premium_income_ratio": 0.03,
                    "product_category": "Life",
                }
            ]
        )
        customers = pd.DataFrame(
            [
                {
                    "customer_id": "CUST-1",
                    "age": 40,
                    "customer_tenure_years": 5.0,
                    "region": "Central",
                }
            ]
        )

        random.seed(7)
        np.random.seed(7)
        central_payments = generate_payments(policies, customers)

        customers["region"] = "Northern"
        random.seed(7)
        np.random.seed(7)
        northern_payments = generate_payments(policies, customers)

        assert_frame_equal(central_payments, northern_payments)


if __name__ == "__main__":
    unittest.main()
