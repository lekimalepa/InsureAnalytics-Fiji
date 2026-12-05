from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PREDICTIONS_FILE = PROJECT_ROOT / "data" / "synthetic" / "lapse_predictions.csv"

SEGMENT_ORDER = ("Low Risk", "Medium Risk", "High Risk", "Critical Risk")
SEGMENT_ACTIONS = {
    "Low Risk": "Standard Servicing",
    "Medium Risk": "Reminder Campaign",
    "High Risk": "Advisor Review",
    "Critical Risk": "Immediate Contact",
}
REQUIRED_COLUMNS = {
    "policy_id",
    "annual_premium",
    "payment_frequency",
    "missed_payments",
    "lapse_probability",
    "risk_segment",
    "recommended_action",
}

st.set_page_config(
    page_title="Retention intelligence | InsureAnalytics Fiji",
    page_icon=":material/support_agent:",
    layout="wide",
)

st.title("Retention intelligence centre")
st.caption(
    "Prioritize policy-level retention follow-up using synthetic lapse risk "
    "and transparent segment-based recommendations."
)

try:
    predictions = pd.read_csv(PREDICTIONS_FILE)
except (OSError, ValueError) as error:
    st.error(f"Unable to load retention predictions: {error}")
    st.stop()

missing_columns = REQUIRED_COLUMNS.difference(predictions.columns)
if missing_columns:
    st.info(
        "Retention outputs are not generated yet. Run "
        "models/lapse_prediction.py to add the required fields: "
        + ", ".join(sorted(missing_columns))
    )
    st.stop()

if predictions.empty:
    st.info("No scored policies are available for retention prioritization.")
    st.stop()

if predictions["policy_id"].duplicated().any():
    st.error("Prediction data contains duplicate policy IDs.")
    st.stop()

numeric_columns = ("annual_premium", "missed_payments", "lapse_probability")
try:
    for column in numeric_columns:
        predictions[column] = pd.to_numeric(predictions[column], errors="raise")
except (TypeError, ValueError) as error:
    st.error(f"Retention data contains invalid numeric values: {error}")
    st.stop()

if (
    predictions[list(numeric_columns)].isna().any().any()
    or not np.isfinite(predictions[list(numeric_columns)].to_numpy()).all()
    or predictions["annual_premium"].lt(0).any()
    or predictions["missed_payments"].lt(0).any()
    or not predictions["missed_payments"].mod(1).eq(0).all()
    or not predictions["lapse_probability"].between(0, 1).all()
):
    st.error("Retention inputs contain values outside their valid ranges.")
    st.stop()

unexpected_frequencies = set(predictions["payment_frequency"].dropna()).difference(
    {"Monthly", "Quarterly"}
)
if predictions["payment_frequency"].isna().any() or unexpected_frequencies:
    unexpected_labels = ", ".join(sorted(unexpected_frequencies)) or "missing values"
    st.error(
        "Prediction data contains missing or unknown payment frequencies: "
        + unexpected_labels
    )
    st.stop()

segments = predictions["risk_segment"].astype("string")
unexpected_segments = set(segments.dropna()).difference(SEGMENT_ORDER)
if segments.isna().any() or unexpected_segments:
    unexpected_labels = ", ".join(sorted(unexpected_segments)) or "missing values"
    st.error(
        "Prediction data contains missing or unknown risk segments: "
        + unexpected_labels
    )
    st.stop()

expected_actions = segments.map(SEGMENT_ACTIONS)
actions = predictions["recommended_action"].astype("string")
if actions.isna().any() or not actions.eq(expected_actions).all():
    st.error("Recommended actions do not match the policy risk segments.")
    st.stop()

high_critical_policies = predictions.loc[
    predictions["risk_segment"].isin(("High Risk", "Critical Risk"))
]
critical_policies = predictions.loc[predictions["risk_segment"].eq("Critical Risk")]
critical_count = len(critical_policies)
high_count = int(predictions["risk_segment"].eq("High Risk").sum())
policies_requiring_intervention = len(high_critical_policies)
premium_at_risk = float(high_critical_policies["annual_premium"].sum())

with st.container(horizontal=True):
    st.metric("Critical Risk policies", f"{critical_count:,}", border=True)
    st.metric("High Risk policies", f"{high_count:,}", border=True)
    st.metric(
        "Policies requiring intervention",
        f"{policies_requiring_intervention:,}",
        help=(
            "High and Critical Risk policies are prioritized for advisor review "
            "or immediate contact."
        ),
        border=True,
    )
    st.metric(
        "Annual premium at risk (source units)",
        f"{premium_at_risk:,.0f}",
        help=(
            "Sum of annual premiums for High and Critical Risk policies; this is "
            "exposure, not expected savings."
        ),
        border=True,
    )

st.caption(
    "Premium amounts use source units because the synthetic data has no currency "
    "code. Premium at risk is gross annual premium exposure, not expected loss "
    "or a forecast of premiums retained."
)

st.divider()
st.subheader("Executive insights")
if critical_policies.empty:
    st.info("There are currently no Critical Risk policies.")
else:
    critical_premium = float(critical_policies["annual_premium"].sum())
    repeated_miss_share = critical_policies["missed_payments"].ge(2).mean()
    monthly_share = critical_policies["payment_frequency"].eq("Monthly").mean()
    st.markdown(
        f"- **{critical_count:,}** policies are classified as Critical Risk.\n"
        f"- These policies represent **{critical_premium:,.0f}** in annual "
        "premium exposure (source units).\n"
        f"- **{repeated_miss_share:.0%}** have two or more missed payments.\n"
        f"- **{monthly_share:.0%}** use monthly payment frequency."
    )
if high_critical_policies.empty:
    st.info("No High or Critical Risk policies currently require intervention.")
else:
    st.markdown(
        f"High and Critical Risk policies together account for "
        f"**{premium_at_risk:,.0f}** in annual premium exposure (source units). "
        "Review the recommended action with an advisor before contacting a "
        "policyholder."
    )

st.divider()
st.subheader("Retention opportunity table")
if high_critical_policies.empty:
    st.info("No policies are currently prioritized for retention outreach.")
else:
    segment_priority = {"Critical Risk": 0, "High Risk": 1}
    top_opportunities = (
        high_critical_policies.assign(
            _segment_priority=high_critical_policies["risk_segment"].map(
                segment_priority
            )
        )
        .sort_values(
            ["_segment_priority", "lapse_probability", "annual_premium"],
            ascending=[True, False, False],
        )
        .head(20)
        .rename(
            columns={
                "policy_id": "Policy",
                "risk_segment": "Risk",
                "lapse_probability": "Probability",
                "recommended_action": "Action",
                "annual_premium": "Annual premium (source units)",
            }
        )
    )
    st.dataframe(
        top_opportunities[
            [
                "Policy",
                "Risk",
                "Probability",
                "Action",
                "Annual premium (source units)",
            ]
        ],
        column_config={
            "Probability": st.column_config.NumberColumn(format="percent"),
            "Annual premium (source units)": st.column_config.NumberColumn(
                format="localized"
            ),
        },
        hide_index=True,
        width="stretch",
        alt="Highest-priority High and Critical Risk policies with recommended action and annual premium.",
    )
