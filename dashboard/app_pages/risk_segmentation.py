from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PREDICTIONS_FILE = PROJECT_ROOT / "data" / "synthetic" / "lapse_predictions.csv"

SEGMENT_ORDER = ("Low Risk", "Medium Risk", "High Risk", "Critical Risk")
SEGMENT_ACTIONS = {
    "Low Risk": "Annual review",
    "Medium Risk": "Reminder campaign",
    "High Risk": "Advisor engagement",
    "Critical Risk": "Intervention call",
}
REQUIRED_COLUMNS = {
    "policy_id",
    "risk_band",
    "payment_frequency",
    "premium_income_ratio",
    "payment_compliance_rate",
    "missed_payments",
    "lapse_probability",
    "risk_segment",
}

st.set_page_config(
    page_title="Risk segmentation centre | InsureAnalytics Fiji",
    page_icon=":material/monitoring:",
    layout="wide",
)

st.title("Risk segmentation centre")
st.caption(
    "Policy-level synthetic segments combine out-of-fold lapse probabilities "
    "with payment compliance, missed payments, and premium burden. They are "
    "retention-planning indicators, not calibrated real-customer decisions."
)
st.caption(
    "Probability bands set the baseline. Two or more missed payments with "
    "premium burden above 8% escalates to High Risk; the same missed-payment "
    "count with compliance below 70% escalates to Critical Risk. Any missed "
    "payment or compliance at or below 95% escalates to at least Medium Risk."
)

try:
    predictions = pd.read_csv(PREDICTIONS_FILE)
except (OSError, ValueError) as error:
    st.error(f"Unable to load segmentation predictions: {error}")
    st.stop()

missing_columns = REQUIRED_COLUMNS.difference(predictions.columns)
if missing_columns:
    st.info(
        "Risk segmentation outputs are not generated yet. Run "
        "models/lapse_prediction.py to add the required fields: "
        + ", ".join(sorted(missing_columns))
    )
    st.stop()

if predictions.empty:
    st.info("No scored policies are available for risk segmentation.")
    st.stop()

if predictions["policy_id"].duplicated().any():
    st.error("Prediction data contains duplicate policy IDs.")
    st.stop()

numeric_columns = (
    "premium_income_ratio",
    "payment_compliance_rate",
    "missed_payments",
    "lapse_probability",
)
try:
    for column in numeric_columns:
        predictions[column] = pd.to_numeric(predictions[column], errors="raise")
except (TypeError, ValueError) as error:
    st.error(f"Segmentation data contains invalid numeric values: {error}")
    st.stop()

if (
    predictions[list(numeric_columns)].isna().any().any()
    or not predictions["lapse_probability"].between(0, 1).all()
    or not predictions["payment_compliance_rate"].between(0, 1).all()
    or predictions["premium_income_ratio"].lt(0).any()
    or predictions["missed_payments"].lt(0).any()
    or not predictions["missed_payments"].mod(1).eq(0).all()
):
    st.error("Segmentation inputs contain values outside their valid ranges.")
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

segment_counts = (
    predictions.groupby("risk_segment")
    .size()
    .reindex(SEGMENT_ORDER, fill_value=0)
)
with st.container(horizontal=True):
    for segment in SEGMENT_ORDER:
        st.metric(segment, f"{int(segment_counts[segment]):,}", border=True)

segmentation_df = (
    segment_counts.rename("count")
    .rename_axis("risk_segment")
    .reset_index()
)
distribution_column, insight_column = st.columns((1, 1), gap="large")

with distribution_column:
    st.subheader("Segment distribution")
    segmentation_chart = px.pie(
        segmentation_df,
        names="risk_segment",
        values="count",
        hole=0.5,
        category_orders={"risk_segment": list(SEGMENT_ORDER)},
        color="risk_segment",
        labels={"risk_segment": "Risk segment", "count": "Policies"},
    )
    segmentation_chart.update_traces(textposition="inside", textinfo="label+percent")
    segmentation_chart.update_layout(
        height=400,
        margin=dict(l=20, r=20, t=20, b=20),
        legend_title_text="Risk segment",
    )
    st.plotly_chart(
        segmentation_chart,
        width="stretch",
        alt=(
            "Most policies are Low or Medium Risk; "
            f"{int(segment_counts['Critical Risk']):,} are Critical Risk."
        ),
    )

with insight_column:
    st.subheader("Executive risk insights")
    high_risk_policies = predictions.loc[
        predictions["risk_segment"].isin(("High Risk", "Critical Risk"))
    ]
    critical_count = int(segment_counts["Critical Risk"])
    very_high_probability_count = int(
        predictions["lapse_probability"].ge(0.80).sum()
    )
    st.markdown(
        f"- **{critical_count:,}** policies are classified as Critical Risk.\n"
        f"- **{very_high_probability_count:,}** policies have lapse probability "
        "at or above 80%."
    )
    if high_risk_policies.empty:
        st.info("There are currently no High or Critical Risk policies.")
    else:
        monthly_share = high_risk_policies["payment_frequency"].eq("Monthly").mean()
        missed_share = high_risk_policies["missed_payments"].gt(0).mean()
        affordability_share = (
            high_risk_policies["premium_income_ratio"].gt(0.08).mean()
        )
        st.markdown(
            f"- Monthly policies make up **{monthly_share:.0%}** of High/Critical "
            "Risk policies.\n"
            f"- **{missed_share:.0%}** of High/Critical Risk policies have at least "
            "one missed payment.\n"
            f"- **{affordability_share:.0%}** have premium burden above 8% of "
            "income."
        )

st.divider()
st.subheader("Retention recommendations")
recommendation_df = pd.DataFrame(
    [
        {
            "Risk segment": segment,
            "Policies": int(segment_counts[segment]),
            "Recommended action": SEGMENT_ACTIONS[segment],
        }
        for segment in SEGMENT_ORDER
    ]
)
st.dataframe(
    recommendation_df,
    hide_index=True,
    width="stretch",
    alt="Policy counts and recommended retention actions by risk segment.",
)

st.divider()
st.subheader("Top critical-risk policies")
critical_policies = (
    predictions.loc[predictions["risk_segment"].eq("Critical Risk")]
    .sort_values(
        ["lapse_probability", "missed_payments"],
        ascending=[False, False],
    )
    .head(20)
    .rename(
        columns={
            "policy_id": "Policy ID",
            "risk_band": "Rule-based risk band",
            "payment_frequency": "Payment frequency",
            "lapse_probability": "Lapse probability",
            "payment_compliance_rate": "Payment compliance",
            "missed_payments": "Missed payments",
            "premium_income_ratio": "Premium burden",
        }
    )
)
if critical_policies.empty:
    st.info("There are currently no Critical Risk policies.")
else:
    st.dataframe(
        critical_policies[
            [
                "Policy ID",
                "Lapse probability",
                "Payment compliance",
                "Missed payments",
                "Premium burden",
                "Payment frequency",
                "Rule-based risk band",
            ]
        ],
        column_config={
            "Lapse probability": st.column_config.NumberColumn(format="percent"),
            "Payment compliance": st.column_config.NumberColumn(format="percent"),
            "Premium burden": st.column_config.NumberColumn(format="percent"),
        },
        hide_index=True,
        width="stretch",
        alt="Top 20 Critical Risk policies and their lapse and payment indicators.",
    )
