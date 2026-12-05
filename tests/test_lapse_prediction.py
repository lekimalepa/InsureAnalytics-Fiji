import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

from models.customer_value import (
    add_customer_value_fields,
    customer_retention_action,
)
from models.lapse_prediction import (
    assign_risk_segment,
    retention_action,
    save_model_outputs,
)


class RiskSegmentationTests(unittest.TestCase):
    def test_probability_bands_set_the_minimum_segment(self):
        cases = [
            (0.299, "Low Risk"),
            (0.30, "Medium Risk"),
            (0.599, "Medium Risk"),
            (0.60, "High Risk"),
            (0.799, "High Risk"),
            (0.80, "Critical Risk"),
        ]

        for probability, expected_segment in cases:
            with self.subTest(probability=probability):
                self.assertEqual(
                    assign_risk_segment(probability, 0.96, 0, 0.03),
                    expected_segment,
                )

    def test_behavioral_signals_only_escalate_probability_segment(self):
        cases = [
            (0.20, 0.96, 2, 0.09, "High Risk"),
            (0.20, 0.69, 2, 0.03, "Critical Risk"),
            (0.20, 0.70, 2, 0.09, "High Risk"),
            (0.20, 0.95, 0, 0.03, "Medium Risk"),
            (0.20, 0.951, 0, 0.03, "Low Risk"),
            (0.60, 0.96, 0, 0.03, "High Risk"),
        ]

        for probability, compliance, missed, ratio, expected_segment in cases:
            with self.subTest(
                probability=probability,
                compliance=compliance,
                missed=missed,
                ratio=ratio,
            ):
                self.assertEqual(
                    assign_risk_segment(
                        probability,
                        compliance,
                        missed,
                        ratio,
                    ),
                    expected_segment,
                )

    def test_saved_predictions_include_segment_and_retention_fields(self):
        model_data = pd.DataFrame(
            [
                {
                    "policy_id": "POL-LOW",
                    "customer_id": "CUST-LOW",
                    "risk_band": "Low",
                    "payment_frequency": "Monthly",
                    "annual_premium": 1200.0,
                    "customer_tenure_years": 2.0,
                    "premium_income_ratio": 0.03,
                    "payment_compliance_rate": 1.0,
                    "missed_payments": 0,
                },
                {
                    "policy_id": "POL-CRITICAL",
                    "customer_id": "CUST-CRITICAL",
                    "risk_band": "High",
                    "payment_frequency": "Monthly",
                    "annual_premium": 2400.0,
                    "customer_tenure_years": 1.5,
                    "premium_income_ratio": 0.03,
                    "payment_compliance_rate": 0.5,
                    "missed_payments": 3,
                },
            ]
        )

        with tempfile.TemporaryDirectory() as temporary_directory:
            predictions_file = Path(temporary_directory) / "predictions.csv"
            metrics_file = Path(temporary_directory) / "metrics.json"
            with (
                patch("models.lapse_prediction.PREDICTIONS_FILE", predictions_file),
                patch("models.lapse_prediction.METRICS_FILE", metrics_file),
                patch(
                    "models.lapse_prediction.source_file_timestamps",
                    return_value={},
                ),
            ):
                save_model_outputs(
                    model_data,
                    np.array([0.1, 0.4]),
                    {"accuracy": 0.8},
                )

            saved_predictions = pd.read_csv(predictions_file)

        self.assertIn("payment_compliance_rate", saved_predictions.columns)
        self.assertEqual(
            saved_predictions["risk_segment"].tolist(),
            ["Critical Risk", "Low Risk"],
        )
        self.assertIn("annual_premium", saved_predictions.columns)
        self.assertEqual(
            saved_predictions["recommended_action"].tolist(),
            ["Immediate Contact", "Standard Servicing"],
        )
        self.assertEqual(
            saved_predictions["customer_lifetime_value"].tolist(),
            [3600.0, 2400.0],
        )
        self.assertEqual(
            saved_predictions["future_portfolio_value"].tolist(),
            [900.0, 2400.0],
        )
        self.assertEqual(
            saved_predictions["customer_value_segment"].tolist(),
            ["Platinum", "Bronze"],
        )

    def test_retention_actions_cover_segments_and_unknown_values(self):
        cases = [
            ("Low Risk", "Standard Servicing"),
            ("Medium Risk", "Reminder Campaign"),
            ("High Risk", "Advisor Review"),
            ("Critical Risk", "Immediate Contact"),
            ("Unrecognized", "Standard Servicing"),
        ]

        for segment, expected_action in cases:
            with self.subTest(segment=segment):
                self.assertEqual(retention_action(segment), expected_action)

    def test_customer_value_aggregates_policy_value_and_preserves_ties(self):
        predictions = pd.DataFrame(
            [
                {
                    "customer_id": "CUST-A",
                    "customer_tenure_years": 2.0,
                    "annual_premium": 100.0,
                    "risk_segment": "Low Risk",
                },
                {
                    "customer_id": "CUST-A",
                    "customer_tenure_years": 2.0,
                    "annual_premium": 200.0,
                    "risk_segment": "Critical Risk",
                },
                {
                    "customer_id": "CUST-B",
                    "customer_tenure_years": 2.0,
                    "annual_premium": 500.0,
                    "risk_segment": "High Risk",
                },
                {
                    "customer_id": "CUST-C",
                    "customer_tenure_years": 2.0,
                    "annual_premium": 300.0,
                    "risk_segment": "Medium Risk",
                },
                {
                    "customer_id": "CUST-D",
                    "customer_tenure_years": 2.0,
                    "annual_premium": 100.0,
                    "risk_segment": "Low Risk",
                },
                {
                    "customer_id": "CUST-E",
                    "customer_tenure_years": 2.0,
                    "annual_premium": 50.0,
                    "risk_segment": "Low Risk",
                },
            ]
        )

        valued_predictions = add_customer_value_fields(predictions)

        self.assertEqual(
            valued_predictions["customer_lifetime_value"].tolist(),
            [200.0, 400.0, 1000.0, 600.0, 200.0, 100.0],
        )
        self.assertEqual(
            valued_predictions["future_portfolio_value"].tolist(),
            [200.0, 100.0, 500.0, 480.0, 100.0, 50.0],
        )
        self.assertEqual(
            valued_predictions.loc[
                valued_predictions["customer_id"].eq("CUST-A"),
                "customer_risk_segment",
            ].unique().tolist(),
            ["Critical Risk"],
        )
        self.assertEqual(
            valued_predictions.loc[
                valued_predictions["customer_id"].isin(("CUST-A", "CUST-C")),
                ["customer_id", "customer_value_segment"],
            ]
            .drop_duplicates()["customer_value_segment"]
            .nunique(),
            1,
        )
        self.assertEqual(
            valued_predictions.loc[
                valued_predictions["customer_id"].eq("CUST-A"),
                "customer_recommended_action",
            ].unique().tolist(),
            ["Automated Retention"],
        )

    def test_customer_retention_matrix_actions(self):
        cases = [
            ("Platinum", "Critical Risk", "Immediate Intervention"),
            ("Platinum", "Medium Risk", "Relationship Management"),
            ("Gold", "Critical Risk", "Automated Retention"),
            ("Bronze", "Low Risk", "Standard Servicing"),
        ]

        for value_segment, risk_segment, expected_action in cases:
            with self.subTest(
                value_segment=value_segment,
                risk_segment=risk_segment,
            ):
                self.assertEqual(
                    customer_retention_action(value_segment, risk_segment),
                    expected_action,
                )


if __name__ == "__main__":
    unittest.main()
