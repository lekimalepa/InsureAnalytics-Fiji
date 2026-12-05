from pathlib import Path
import sys

import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from models.customer_value import (
    RISK_SEGMENTS,
    VALUE_RISK_MULTIPLIERS,
    VALUE_SEGMENTS,
    assign_customer_value_segments,
    customer_retention_action,
)

PREDICTIONS_FILE = PROJECT_ROOT / "data" / "synthetic" / "lapse_predictions.csv"

REQUIRED_COLUMNS = {
    "policy_id",
    "customer_id",
    "annual_premium",
    "customer_tenure_years",
    "lapse_probability",
    "risk_segment",
    "customer_lifetime_value",
    "future_portfolio_value",
    "customer_value_segment",
    "customer_risk_segment",
    "customer_recommended_action",
}
VALUE_SEGMENT_ORDER = VALUE_SEGMENTS
HIGH_VALUE_SEGMENT = "Platinum"
HIGH_RISK_SEGMENTS = ("High Risk", "Critical Risk")
RISK_RANKS = {segment: rank for rank, segment in enumerate(RISK_SEGMENTS)}

st.set_page_config(
    page_title="Customer value centre | InsureAnalytics Fiji",
    page_icon=":material/diamond:",
    layout="wide",
)

st.title("Customer value centre")
st.caption(
    "Customer-level lifetime value and risk-adjusted portfolio exposure "
    "for the scored synthetic Monthly and Quarterly policy cohort."
)

try:
    predictions = pd.read_csv(PREDICTIONS_FILE)
except (OSError, ValueError) as error:
    st.error(f"Unable to load customer value predictions: {error}")
    st.stop()

missing_columns = REQUIRED_COLUMNS.difference(predictions.columns)
if missing_columns:
    st.info(
        "Customer value outputs are not generated yet. Run "
        "models/lapse_prediction.py to add the required fields: "
        + ", ".join(sorted(missing_columns))
    )
    st.stop()

if predictions.empty:
    st.info("No scored policies are available for customer value analysis.")
    st.stop()

if predictions["policy_id"].duplicated().any():
    st.error("Prediction data contains duplicate policy IDs.")
    st.stop()

numeric_columns = (
    "annual_premium",
    "customer_tenure_years",
    "lapse_probability",
    "customer_lifetime_value",
    "future_portfolio_value",
)
try:
    for column in numeric_columns:
        predictions[column] = pd.to_numeric(predictions[column], errors="raise")
except (TypeError, ValueError) as error:
    st.error(f"Customer value data contains invalid numeric values: {error}")
    st.stop()

if (
    predictions[["customer_id", *numeric_columns]].isna().any().any()
    or not np.isfinite(predictions[list(numeric_columns)].to_numpy()).all()
    or predictions[
        [
            "annual_premium",
            "customer_tenure_years",
            "customer_lifetime_value",
            "future_portfolio_value",
        ]
    ]
    .lt(0)
    .any()
    .any()
    or not predictions["lapse_probability"].between(0, 1).all()
):
    st.error("Customer value inputs contain values outside their valid ranges.")
    st.stop()

for column in ("risk_segment", "customer_risk_segment"):
    unexpected_segments = set(predictions[column].dropna()).difference(RISK_SEGMENTS)
    if predictions[column].isna().any() or unexpected_segments:
        unexpected_labels = ", ".join(sorted(unexpected_segments)) or "missing values"
        st.error(f"Prediction data contains invalid {column} values: {unexpected_labels}")
        st.stop()

unexpected_value_segments = set(
    predictions["customer_value_segment"].dropna()
).difference(VALUE_SEGMENT_ORDER)
if predictions["customer_value_segment"].isna().any() or unexpected_value_segments:
    unexpected_labels = ", ".join(sorted(unexpected_value_segments)) or "missing values"
    st.error(
        "Prediction data contains invalid customer value segments: "
        + unexpected_labels
    )
    st.stop()

expected_clv = predictions["annual_premium"] * predictions["customer_tenure_years"]
expected_future_value = expected_clv * predictions["risk_segment"].map(
    VALUE_RISK_MULTIPLIERS
)
if not np.allclose(
    predictions["customer_lifetime_value"],
    expected_clv,
    rtol=0,
    atol=1e-6,
) or not np.allclose(
    predictions["future_portfolio_value"],
    expected_future_value,
    rtol=0,
    atol=1e-6,
):
    st.error("Customer value outputs do not match the documented calculation.")
    st.stop()

customer_metadata = predictions.groupby("customer_id").agg(
    value_segment_count=("customer_value_segment", "nunique"),
    risk_segment_count=("customer_risk_segment", "nunique"),
    action_count=("customer_recommended_action", "nunique"),
    tenure_count=("customer_tenure_years", "nunique"),
)
if customer_metadata.gt(1).any().any():
    st.error("Customer-level value or risk fields differ across policy rows.")
    st.stop()

expected_customer_risk = (
    predictions.assign(
        _risk_rank=predictions["risk_segment"].map(RISK_RANKS)
    )
    .groupby("customer_id")["_risk_rank"]
    .max()
    .map({rank: segment for segment, rank in RISK_RANKS.items()})
)
actual_customer_risk = predictions.groupby("customer_id")[
    "customer_risk_segment"
].first()
if not expected_customer_risk.eq(actual_customer_risk).all():
    st.error("Customer risk does not reflect the highest policy risk segment.")
    st.stop()

expected_actions = [
    customer_retention_action(value_segment, risk_segment)
    for value_segment, risk_segment in zip(
        predictions["customer_value_segment"],
        predictions["customer_risk_segment"],
        strict=True,
    )
]
if not predictions["customer_recommended_action"].eq(expected_actions).all():
    st.error("Customer recommendations do not match the value-risk matrix.")
    st.stop()

customers = (
    predictions.groupby("customer_id", as_index=False)
    .agg(
        customer_lifetime_value=("customer_lifetime_value", "sum"),
        future_portfolio_value=("future_portfolio_value", "sum"),
        customer_value_segment=("customer_value_segment", "first"),
        customer_risk_segment=("customer_risk_segment", "first"),
        customer_recommended_action=("customer_recommended_action", "first"),
        lapse_probability=("lapse_probability", "max"),
        policy_count=("policy_id", "nunique"),
    )
)
expected_value_segments = assign_customer_value_segments(
    customers.set_index("customer_id")["customer_lifetime_value"]
)
actual_value_segments = customers.set_index("customer_id")[
    "customer_value_segment"
]
if not expected_value_segments.eq(actual_value_segments).all():
    st.error("Customer value segments do not match the calculated CLV cutoffs.")
    st.stop()

portfolio_clv = float(customers["customer_lifetime_value"].sum())
at_risk_customers = customers.loc[
    customers["customer_risk_segment"].isin(HIGH_RISK_SEGMENTS)
]
at_risk_value = float(at_risk_customers["future_portfolio_value"].sum())
platinum_customers = customers.loc[
    customers["customer_value_segment"].eq(HIGH_VALUE_SEGMENT)
]
critical_customers = customers.loc[
    customers["customer_risk_segment"].eq("Critical Risk")
]
critical_future_value = float(critical_customers["future_portfolio_value"].sum())
platinum_value_share = (
    float(platinum_customers["customer_lifetime_value"].sum() / portfolio_clv)
    if portfolio_clv > 0
    else 0.0
)

with st.container(horizontal=True):
    st.metric(
        "Portfolio customer value (source units)",
        f"{portfolio_clv:,.0f}",
        border=True,
    )
    st.metric(
        "Risk-adjusted value at risk (source units)",
        f"{at_risk_value:,.0f}",
        help=(
            "Sum of risk-adjusted future portfolio value for customers whose "
            "highest policy risk is High or Critical."
        ),
        border=True,
    )
    st.metric(
        "Platinum customers",
        f"{len(platinum_customers):,}",
        help="Top-10% CLV cutoff; customers tied at a cutoff stay in the same segment.",
        border=True,
    )
    st.metric(
        "Average customer CLV (source units)",
        f"{customers['customer_lifetime_value'].mean():,.0f}",
        border=True,
    )

st.caption(
    "Values use source units because the synthetic data has no currency code. "
    "Values cover scored Monthly and Quarterly policies; annual policies are "
    "excluded. Customer CLV sums annual premium × tenure across scored "
    "policies. Future portfolio value applies a heuristic multiplier by policy "
    "risk; it is not discounted cash flow, expected savings, or a calibrated "
    "forecast."
)

st.divider()
st.subheader("Customer value intelligence")
st.markdown(
    f"- Portfolio customer lifetime value is estimated at "
    f"**{portfolio_clv:,.0f}** source units.\n"
    f"- Critical-risk customers account for **{critical_future_value:,.0f}** "
    "source units of risk-adjusted future portfolio value.\n"
    f"- Platinum customers account for **{platinum_value_share:.0%}** of total "
    "customer CLV.\n"
    "- Prioritize Platinum customers with High or Critical Risk for immediate "
    "intervention; other combinations follow the value-risk action matrix."
)

distribution_column, scatter_column = st.columns(2, gap="large")
with distribution_column:
    st.subheader("Customer CLV distribution")
    clv_histogram = px.histogram(
        customers,
        x="customer_lifetime_value",
        color="customer_value_segment",
        nbins=30,
        category_orders={"customer_value_segment": list(VALUE_SEGMENT_ORDER)},
        labels={
            "customer_lifetime_value": "Customer CLV (source units)",
            "customer_value_segment": "Value segment",
            "count": "Customers",
        },
    )
    clv_histogram.update_layout(
        height=400,
        margin=dict(l=20, r=20, t=20, b=20),
        legend_title_text="Value segment",
    )
    st.plotly_chart(
        clv_histogram,
        width="stretch",
        alt="Distribution of customer lifetime value, colored by customer value segment.",
    )

with scatter_column:
    st.subheader("Customer value vs. churn risk")
    value_risk_scatter = px.scatter(
        customers,
        x="customer_lifetime_value",
        y="lapse_probability",
        color="customer_risk_segment",
        hover_data=[
            "customer_id",
            "customer_value_segment",
            "future_portfolio_value",
            "policy_count",
            "customer_recommended_action",
        ],
        category_orders={"customer_risk_segment": list(RISK_SEGMENTS)},
        labels={
            "customer_lifetime_value": "Customer CLV (source units)",
            "lapse_probability": "Highest policy lapse probability",
            "customer_risk_segment": "Customer risk",
        },
    )
    value_risk_scatter.update_layout(
        height=400,
        margin=dict(l=20, r=20, t=20, b=20),
        legend_title_text="Customer risk",
    )
    st.plotly_chart(
        value_risk_scatter,
        width="stretch",
        alt="Customer lifetime value compared with the highest policy lapse probability.",
    )

segment_counts = (
    customers.groupby("customer_value_segment")
    .size()
    .reindex(VALUE_SEGMENT_ORDER, fill_value=0)
)
segment_distribution = (
    segment_counts.rename("customers")
    .rename_axis("customer_value_segment")
    .reset_index()
)
st.subheader("Customer value segments")
segment_column, matrix_column = st.columns(2, gap="large")
with segment_column:
    value_segment_chart = px.pie(
        segment_distribution,
        names="customer_value_segment",
        values="customers",
        hole=0.5,
        category_orders={"customer_value_segment": list(VALUE_SEGMENT_ORDER)},
        labels={"customer_value_segment": "Value segment", "customers": "Customers"},
    )
    value_segment_chart.update_traces(textposition="inside", textinfo="label+percent")
    value_segment_chart.update_layout(
        height=400,
        margin=dict(l=20, r=20, t=20, b=20),
        legend_title_text="Value segment",
    )
    st.plotly_chart(
        value_segment_chart,
        width="stretch",
        alt="Customer counts across Platinum, Gold, Silver, and Bronze value segments.",
    )

with matrix_column:
    matrix_rows = []
    for value_segment in VALUE_SEGMENT_ORDER:
        for risk_segment in RISK_SEGMENTS:
            matching_customers = customers.loc[
                customers["customer_value_segment"].eq(value_segment)
                & customers["customer_risk_segment"].eq(risk_segment)
            ]
            matrix_rows.append(
                {
                    "Value": value_segment,
                    "Risk": risk_segment,
                    "Customers": len(matching_customers),
                    "Recommended action": customer_retention_action(
                        value_segment,
                        risk_segment,
                    ),
                }
            )
    st.dataframe(
        pd.DataFrame(matrix_rows),
        hide_index=True,
        width="stretch",
        alt="Customer counts and recommended action for each value and risk combination.",
    )

st.divider()
st.subheader("Strategic accounts")
strategic_accounts = customers.loc[
    customers["customer_value_segment"].eq(HIGH_VALUE_SEGMENT)
    & customers["customer_risk_segment"].isin(HIGH_RISK_SEGMENTS)
].copy()
if strategic_accounts.empty:
    st.info("No Platinum customers are currently classified as High or Critical Risk.")
else:
    strategic_accounts["_risk_priority"] = strategic_accounts[
        "customer_risk_segment"
    ].map(RISK_RANKS)
    strategic_accounts = strategic_accounts.sort_values(
        ["_risk_priority", "lapse_probability", "customer_lifetime_value"],
        ascending=[False, False, False],
    ).head(20)
    strategic_accounts = strategic_accounts.rename(
        columns={
            "customer_id": "Customer",
            "policy_count": "Policies",
            "customer_value_segment": "Value",
            "customer_risk_segment": "Risk",
            "customer_lifetime_value": "Customer CLV (source units)",
            "future_portfolio_value": "Future value (source units)",
            "lapse_probability": "Highest policy lapse probability",
            "customer_recommended_action": "Recommended action",
        }
    )
    st.dataframe(
        strategic_accounts[
            [
                "Customer",
                "Policies",
                "Value",
                "Risk",
                "Customer CLV (source units)",
                "Future value (source units)",
                "Highest policy lapse probability",
                "Recommended action",
            ]
        ],
        column_config={
            "Customer CLV (source units)": st.column_config.NumberColumn(
                format="localized"
            ),
            "Future value (source units)": st.column_config.NumberColumn(
                format="localized"
            ),
            "Highest policy lapse probability": st.column_config.NumberColumn(
                format="percent"
            ),
        },
        hide_index=True,
        width="stretch",
        alt="Top Platinum customers with High or Critical Risk and their recommended action.",
    )
