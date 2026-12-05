from pathlib import Path
from datetime import datetime
import json

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    classification_report,
    confusion_matrix,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedKFold, cross_val_predict, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

if __package__:
    from .customer_value import RISK_SEGMENTS, add_customer_value_fields
else:
    from customer_value import RISK_SEGMENTS, add_customer_value_fields

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data" / "synthetic"
POLICY_FILE = DATA_DIR / "policies.csv"
CUSTOMER_FILE = DATA_DIR / "customers.csv"
PAYMENT_FILE = DATA_DIR / "premium_payments.csv"
PREDICTIONS_FILE = DATA_DIR / "lapse_predictions.csv"
METRICS_FILE = DATA_DIR / "lapse_model_metrics.json"

CATEGORICAL_FEATURES = [
    "income_band",
    "product_name",
    "product_category",
    "payment_frequency",
]
NUMERIC_FEATURES = [
    "age",
    "customer_tenure_years",
    "annual_premium",
    "premium_income_ratio",
    "history_due_payments",
    "paid_payments",
    "missed_payments",
    "payment_compliance_rate",
]
FEATURES = CATEGORICAL_FEATURES + NUMERIC_FEATURES
MODEL_PAYMENT_FREQUENCIES = ["Monthly", "Quarterly"]
MODEL_POLICY_STATUSES = ["Active", "At Risk", "Watch", "Lapsed"]
LAPSE_COMPLIANCE_THRESHOLD = 0.60
HIGH_LAPSE_PROBABILITY_THRESHOLD = 0.80
HIGH_PREMIUM_INCOME_RATIO = 0.08
REPEATED_MISSED_PAYMENT_THRESHOLD = 2
LOW_COMPLIANCE_THRESHOLD = 0.70
HIGH_COMPLIANCE_THRESHOLD = 0.95
RETENTION_ACTIONS = {
    "Low Risk": "Standard Servicing",
    "Medium Risk": "Reminder Campaign",
    "High Risk": "Advisor Review",
    "Critical Risk": "Immediate Contact",
}


def source_file_timestamps() -> dict[str, int]:
    return {
        path.name: path.stat().st_mtime_ns
        for path in (POLICY_FILE, CUSTOMER_FILE, PAYMENT_FILE)
    }


def assign_risk_segment(
    probability: float,
    payment_compliance_rate: float,
    missed_payments: int,
    premium_income_ratio: float,
) -> str:
    if probability < 0.30:
        probability_segment = 0
    elif probability < 0.60:
        probability_segment = 1
    elif probability < HIGH_LAPSE_PROBABILITY_THRESHOLD:
        probability_segment = 2
    else:
        probability_segment = 3

    if (
        payment_compliance_rate < LOW_COMPLIANCE_THRESHOLD
        and missed_payments >= REPEATED_MISSED_PAYMENT_THRESHOLD
    ):
        behavior_segment = 3
    elif (
        premium_income_ratio > HIGH_PREMIUM_INCOME_RATIO
        and missed_payments >= REPEATED_MISSED_PAYMENT_THRESHOLD
    ):
        behavior_segment = 2
    elif (
        missed_payments > 0
        or payment_compliance_rate <= HIGH_COMPLIANCE_THRESHOLD
    ):
        behavior_segment = 1
    else:
        behavior_segment = 0

    return RISK_SEGMENTS[max(probability_segment, behavior_segment)]


def retention_action(segment: str) -> str:
    return RETENTION_ACTIONS.get(segment, "Standard Servicing")


def save_model_outputs(
    model_data: pd.DataFrame,
    lapse_probabilities: np.ndarray,
    metrics: dict[str, float | int | str],
) -> None:
    predictions = model_data[
        [
            "policy_id",
            "customer_id",
            "risk_band",
            "payment_frequency",
            "annual_premium",
            "customer_tenure_years",
            "premium_income_ratio",
            "payment_compliance_rate",
            "missed_payments",
        ]
    ].copy()
    predictions["lapse_probability"] = lapse_probabilities
    predictions["risk_segment"] = [
        assign_risk_segment(probability, compliance, missed, premium_ratio)
        for probability, compliance, missed, premium_ratio in zip(
            predictions["lapse_probability"],
            predictions["payment_compliance_rate"],
            predictions["missed_payments"],
            predictions["premium_income_ratio"],
            strict=True,
        )
    ]
    predictions["recommended_action"] = predictions["risk_segment"].map(
        retention_action
    )
    predictions = add_customer_value_fields(predictions)
    predictions.sort_values(
        "lapse_probability",
        ascending=False,
    ).to_csv(PREDICTIONS_FILE, index=False)

    metrics_with_context = {
        **metrics,
        "eligible_policies": len(model_data),
        "high_lapse_probability_threshold": HIGH_LAPSE_PROBABILITY_THRESHOLD,
        "evaluated_at": datetime.now().astimezone().isoformat(
            timespec="seconds"
        ),
        "source_file_timestamps_ns": source_file_timestamps(),
    }
    METRICS_FILE.write_text(
        json.dumps(metrics_with_context, indent=2),
        encoding="utf-8",
    )


def summarize_payments(payments: pd.DataFrame) -> pd.DataFrame:
    summary = (
        payments.assign(
            paid_payments=payments["payment_status"].eq("Paid").astype(int),
            missed_payments=payments["payment_status"].eq("Missed").astype(int),
        )
        .groupby("policy_id", as_index=False)
        .agg(
            due_payments=("payment_id", "count"),
            paid_payments=("paid_payments", "sum"),
            missed_payments=("missed_payments", "sum"),
        )
    )
    summary["payment_compliance_rate"] = (
        summary["paid_payments"] / summary["due_payments"]
    ).round(4)
    return summary


def source_feature(encoded_feature: str) -> str:
    if encoded_feature.startswith("numeric__"):
        return encoded_feature.removeprefix("numeric__")

    categorical_feature = encoded_feature.removeprefix("categorical__")
    for feature in CATEGORICAL_FEATURES:
        if categorical_feature.startswith(f"{feature}_"):
            return feature

    return categorical_feature


def main() -> None:
    for path in (POLICY_FILE, CUSTOMER_FILE, PAYMENT_FILE):
        if not path.is_file():
            raise FileNotFoundError(
                f"Required synthetic dataset not found: {path}. "
                "Run src/data_generator.py first."
            )

    policies = pd.read_csv(POLICY_FILE)
    customers = pd.read_csv(CUSTOMER_FILE)
    payments = pd.read_csv(PAYMENT_FILE)

    required_policy_columns = {
        "policy_id",
        "customer_id",
        "policy_status",
        "payment_frequency",
        "product_name",
        "product_category",
        "annual_premium",
        "premium_income_ratio",
        "paid_payments",
        "missed_payments",
        "payment_compliance_rate",
        "history_due_payments",
        "customer_region",
    }
    missing_columns = required_policy_columns.difference(policies.columns)
    if missing_columns:
        raise ValueError(
            "Policy data is missing required columns: "
            + ", ".join(sorted(missing_columns))
        )

    required_customer_columns = {
        "customer_id",
        "age",
        "income_band",
        "customer_tenure_years",
    }
    missing_columns = required_customer_columns.difference(customers.columns)
    if missing_columns:
        raise ValueError(
            "Customer data is missing required columns: "
            + ", ".join(sorted(missing_columns))
        )

    payments["due_date"] = pd.to_datetime(payments["due_date"], errors="raise")
    observation_start = payments["due_date"].min()
    if pd.isna(observation_start):
        raise ValueError("Payment data has no scheduled due dates.")
    followup_start = observation_start + pd.DateOffset(months=6)

    history_summary = summarize_payments(
        payments.loc[payments["due_date"] < followup_start]
    ).rename(
        columns={
            "due_payments": "history_due_payments",
        }
    )
    followup_summary = summarize_payments(
        payments.loc[payments["due_date"] >= followup_start]
    ).rename(
        columns={
            "due_payments": "followup_due_payments",
            "paid_payments": "followup_paid_payments",
            "missed_payments": "followup_missed_payments",
            "payment_compliance_rate": "followup_compliance_rate",
        }
    )

    policy_features = (
        policies.merge(
            customers[list(required_customer_columns)],
            on="customer_id",
            how="left",
            validate="many_to_one",
        )
        .merge(
            history_summary,
            on="policy_id",
            how="left",
            validate="one_to_one",
            suffixes=("", "_calculated"),
        )
        .merge(
            followup_summary[
                ["policy_id", "followup_due_payments", "followup_compliance_rate"]
            ],
            on="policy_id",
            how="left",
            validate="one_to_one",
        )
    )

    history_columns = [
        ("paid_payments", "paid_payments_calculated"),
        ("missed_payments", "missed_payments_calculated"),
        ("payment_compliance_rate", "payment_compliance_rate_calculated"),
        ("history_due_payments", "history_due_payments_calculated"),
    ]
    for stored_column, calculated_column in history_columns:
        if not np.allclose(
            policy_features[stored_column],
            policy_features[calculated_column],
            rtol=0,
            atol=0.0001,
        ):
            raise ValueError(
                f"Stored {stored_column} values do not match payment history."
            )

    eligible = (
        policy_features["payment_frequency"].isin(MODEL_PAYMENT_FREQUENCIES)
        & policy_features["policy_status"].isin(MODEL_POLICY_STATUSES)
        & policy_features["history_due_payments_calculated"].gt(0)
        & policy_features["followup_due_payments"].gt(0)
    )
    model_data = policy_features.loc[eligible].copy()
    if model_data.empty:
        raise ValueError(
            "No eligible Monthly or Quarterly policies have payment records "
            "in both the history and follow-up periods."
        )

    target = model_data["followup_compliance_rate"].lt(
        LAPSE_COMPLIANCE_THRESHOLD
    ).astype(int)
    status_target = model_data["policy_status"].eq("Lapsed").astype(int)
    if not target.equals(status_target):
        raise ValueError(
            "Policy statuses do not match the generated follow-up payment outcomes."
        )

    missing_values = model_data[FEATURES].isna().sum()
    missing_values = missing_values[missing_values > 0]
    if not missing_values.empty:
        raise ValueError(
            "Model cohort contains missing feature values: "
            + ", ".join(
                f"{column}={int(count)}"
                for column, count in missing_values.items()
            )
        )

    class_counts = target.value_counts()
    if len(class_counts) != 2 or int(class_counts.min()) < 2:
        raise ValueError(
            "Training requires at least two records for both non-lapse and "
            "lapse follow-up outcomes."
        )

    features = model_data[FEATURES]
    regions = model_data["customer_region"]
    (
        x_train,
        x_test,
        y_train,
        y_test,
        _,
        region_test,
    ) = train_test_split(
        features,
        target,
        regions,
        test_size=0.30,
        random_state=42,
        stratify=target,
    )

    preprocessor = ColumnTransformer(
        transformers=[
            (
                "categorical",
                OneHotEncoder(handle_unknown="ignore"),
                CATEGORICAL_FEATURES,
            ),
            ("numeric", "passthrough", NUMERIC_FEATURES),
        ]
    )
    model = Pipeline(
        steps=[
            ("preprocessor", preprocessor),
            (
                "classifier",
                RandomForestClassifier(
                    n_estimators=200,
                    class_weight="balanced",
                    random_state=42,
                ),
            ),
        ]
    )
    model.fit(x_train, y_train)

    predictions = model.predict(x_test)
    lapse_probabilities = model.predict_proba(x_test)[:, 1]
    baseline_accuracy = max(y_test.value_counts(normalize=True))
    model_accuracy = accuracy_score(y_test, predictions)
    model_balanced_accuracy = balanced_accuracy_score(y_test, predictions)
    model_roc_auc = roc_auc_score(y_test, lapse_probabilities)
    cross_validated_probabilities = cross_val_predict(
        model,
        features,
        target,
        cv=StratifiedKFold(n_splits=5, shuffle=True, random_state=42),
        method="predict_proba",
    )[:, 1]
    cross_validated_predictions = (
        cross_validated_probabilities >= 0.5
    ).astype(int)
    cross_validated_accuracy = float(
        accuracy_score(target, cross_validated_predictions)
    )
    cross_validated_balanced_accuracy = float(
        balanced_accuracy_score(target, cross_validated_predictions)
    )
    cross_validated_roc_auc = float(
        roc_auc_score(target, cross_validated_probabilities)
    )
    cross_validated_metrics = {
        "accuracy": cross_validated_accuracy,
        "balanced_accuracy": cross_validated_balanced_accuracy,
        "roc_auc": cross_validated_roc_auc,
        "evaluation_policies": len(model_data),
        "evaluation_method": "5-fold stratified cross-validation",
    }

    save_model_outputs(
        model_data,
        cross_validated_probabilities,
        {
            **cross_validated_metrics,
            "holdout_accuracy": float(model_accuracy),
            "holdout_balanced_accuracy": float(model_balanced_accuracy),
            "holdout_roc_auc": float(model_roc_auc),
            "holdout_test_policies": len(x_test),
        },
    )

    print("=" * 60)
    print("BEHAVIOR-DRIVEN LAPSE PREDICTION")
    print("=" * 60)
    print(f"Eligible policies: {len(model_data):,}")
    print(
        "Excluded annual policies: "
        f"{int(policies['payment_frequency'].eq('Annually').sum()):,}"
    )
    print(f"Training policies: {len(x_train):,}")
    print(f"Test policies: {len(x_test):,}")
    print(f"Follow-up lapse rate: {target.mean() * 100:.2f}%")
    print()
    print(f"Majority-class baseline accuracy: {baseline_accuracy * 100:.2f}%")
    print(f"Model accuracy: {model_accuracy * 100:.2f}%")
    print(
        "Balanced accuracy: "
        f"{model_balanced_accuracy * 100:.2f}%"
    )
    print(f"ROC AUC: {model_roc_auc:.3f}")
    print()
    print("Five-fold cross-validation")
    print(f"Accuracy: {cross_validated_accuracy * 100:.2f}%")
    print(
        "Balanced accuracy: "
        f"{cross_validated_balanced_accuracy * 100:.2f}%"
    )
    print(f"ROC AUC: {cross_validated_roc_auc:.3f}")
    print()
    print("Classification report")
    print(
        classification_report(
            y_test,
            predictions,
            labels=[0, 1],
            target_names=["Active", "Lapsed"],
            zero_division=0,
        )
    )
    print("Confusion matrix (rows: actual, columns: predicted)")
    print(
        pd.DataFrame(
            confusion_matrix(y_test, predictions, labels=[0, 1]),
            index=["Actual Active", "Actual Lapsed"],
            columns=["Predicted Active", "Predicted Lapsed"],
        ).to_string()
    )

    region_evaluation = pd.DataFrame(
        {
            "region": region_test.to_numpy(),
            "actual_lapse": y_test.to_numpy(),
            "predicted_lapse": predictions,
        }
    )
    print()
    print("Evaluation by region (region is not a model feature)")
    for region, group in region_evaluation.groupby("region"):
        actual_lapses = int(group["actual_lapse"].sum())
        true_positives = int(
            (
                group["actual_lapse"].eq(1)
                & group["predicted_lapse"].eq(1)
            ).sum()
        )
        recall = (
            true_positives / actual_lapses
            if actual_lapses
            else float("nan")
        )
        print(
            f"{region}: n={len(group)}, "
            f"observed lapse rate={group['actual_lapse'].mean() * 100:.1f}%, "
            f"lapse recall={recall * 100:.1f}%"
            if not np.isnan(recall)
            else f"{region}: n={len(group)}, no lapsed outcomes in holdout"
        )

    encoded_features = model.named_steps["preprocessor"].get_feature_names_out()
    encoded_importance = pd.DataFrame(
        {
            "feature": encoded_features,
            "importance": model.named_steps["classifier"].feature_importances_,
        }
    )
    feature_importance = (
        encoded_importance.assign(
            source_feature=encoded_importance["feature"].map(source_feature)
        )
        .groupby("source_feature", as_index=False)["importance"]
        .sum()
        .rename(
            columns={
                "source_feature": "Feature",
                "importance": "Importance",
            }
        )
        .sort_values("Importance", ascending=False)
    )
    print()
    print("Feature importance (aggregated by input feature)")
    print(
        feature_importance.to_string(
            index=False,
            formatters={"Importance": "{:.4f}".format},
        )
    )
    print()
    print(
        "Synthetic simulation only: the target reflects the generated follow-up "
        "payment window. Annual policies are excluded because they have no "
        "separate payment opportunity in both six-month windows. Region is "
        "reported for subgroup evaluation, not used to generate outcomes or "
        "as a model feature. Do not use these results for real customer decisions."
    )


if __name__ == "__main__":
    main()
