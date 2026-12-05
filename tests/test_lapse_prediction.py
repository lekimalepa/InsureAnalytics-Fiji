import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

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
                    "risk_band": "Low",
                    "payment_frequency": "Monthly",
                    "annual_premium": 1200.0,
                    "premium_income_ratio": 0.03,
                    "payment_compliance_rate": 1.0,
                    "missed_payments": 0,
                },
                {
                    "policy_id": "POL-CRITICAL",
                    "risk_band": "High",
                    "payment_frequency": "Monthly",
                    "annual_premium": 2400.0,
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


if __name__ == "__main__":
    unittest.main()
