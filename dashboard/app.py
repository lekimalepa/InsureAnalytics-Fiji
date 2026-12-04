from __future__ import annotations

from contextlib import closing
from datetime import datetime
import json
from pathlib import Path
import sqlite3

import pandas as pd
import plotly.express as px
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DB_FILE = PROJECT_ROOT / "database" / "insureanalytics.db"
DATA_DIR = PROJECT_ROOT / "data" / "synthetic"
PREDICTIONS_FILE = DATA_DIR / "lapse_predictions.csv"
MODEL_METRICS_FILE = DATA_DIR / "lapse_model_metrics.json"
MODEL_SOURCE_FILES = (
    DATA_DIR / "policies.csv",
    DATA_DIR / "customers.csv",
    DATA_DIR / "premium_payments.csv",
)

KPI_QUERIES = {
    "total_premium": """
        SELECT total_premium_collected
        FROM view_total_premium
    """,
    "collection_rate": """
        SELECT collection_rate_pct
        FROM view_collection_rate
    """,
    "active_policies": """
        SELECT active_policies
        FROM view_active_policies
    """,
    "total_claims": """
        SELECT total_claims
        FROM view_total_claims
    """,
    "loss_ratio": """
        SELECT loss_ratio_pct
        FROM view_loss_ratio
    """,
    "customer_records": """
        SELECT record_count
        FROM view_data_quality_record_counts
        WHERE data_set = 'Customers'
    """,
    "product_records": """
        SELECT record_count
        FROM view_data_quality_record_counts
        WHERE data_set = 'Products'
    """,
    "policy_records": """
        SELECT record_count
        FROM view_data_quality_record_counts
        WHERE data_set = 'Policies'
    """,
    "payment_records": """
        SELECT record_count
        FROM view_data_quality_record_counts
        WHERE data_set = 'Payments'
    """,
}


# A database modification invalidates the cache after an ETL reload.
@st.cache_data(ttl="5m")
def load_dashboard_data(database_mtime_ns: int) -> tuple[
    dict[str, float | int | None],
    str | None,
    pd.DataFrame,
    pd.DataFrame,
    pd.DataFrame,
    pd.DataFrame,
    pd.DataFrame,
    pd.DataFrame,
    pd.DataFrame,
    pd.DataFrame,
    pd.DataFrame,
    pd.DataFrame,
    pd.DataFrame,
    pd.DataFrame,
]:
    del database_mtime_ns  # Streamlit uses the argument as part of the cache key.

    if not DB_FILE.is_file():
        raise FileNotFoundError(f"Database file not found: {DB_FILE}")

    with closing(sqlite3.connect(DB_FILE)) as connection:
        metrics = {
            name: pd.read_sql_query(query, connection).iloc[0, 0]
            for name, query in KPI_QUERIES.items()
        }
        latest_load = pd.read_sql_query(
            """
            SELECT latest_load_timestamp
            FROM view_latest_load
            """,
            connection,
        ).iloc[0, 0]
        latest_load_timestamp = (
            str(latest_load) if pd.notna(latest_load) else None
        )

        policies_by_region = pd.read_sql_query(
            """
            SELECT customer_region, policies
            FROM view_policies_by_region
            ORDER BY policies DESC
            """,
            connection,
        )
        policies_by_product = pd.read_sql_query(
            """
            SELECT product_name, policy_count
            FROM view_premium_by_product
            ORDER BY policy_count DESC
            """,
            connection,
        )
        policy_status = pd.read_sql_query(
            """
            SELECT policy_status, total
            FROM view_policy_status
            ORDER BY total DESC
            """,
            connection,
        )
        policy_risk_bands = pd.read_sql_query(
            """
            SELECT risk_band, total
            FROM view_policy_risk_band
            """,
            connection,
        )
        premium_by_product = pd.read_sql_query(
            """
            SELECT product_name, average_premium
            FROM view_premium_by_product
            ORDER BY average_premium DESC
            """,
            connection,
        )
        premium_by_region = pd.read_sql_query(
            """
            SELECT customer_region, total_annual_premium
            FROM view_premium_by_region
            ORDER BY total_annual_premium DESC
            """,
            connection,
        )
        claims_by_category = pd.read_sql_query(
            """
            SELECT claim_category, total_claims
            FROM view_claims_by_category
            ORDER BY total_claims DESC
            """,
            connection,
        )
        claims_by_status = pd.read_sql_query(
            """
            SELECT claim_status, total
            FROM view_claim_status
            ORDER BY total DESC
            """,
            connection,
        )
        quality_checks = pd.read_sql_query(
            """
            SELECT quality_dimension, check_name, failures, records_checked, passed
            FROM view_data_quality_checks
            ORDER BY
                CASE quality_dimension
                    WHEN 'Completeness' THEN 1
                    WHEN 'Uniqueness' THEN 2
                    WHEN 'Validity' THEN 3
                    WHEN 'Consistency' THEN 4
                    WHEN 'Timeliness' THEN 5
                END,
                check_name
            """,
            connection,
        )
        loss_ratio_by_category = pd.read_sql_query(
            """
            SELECT claim_category, loss_ratio_pct
            FROM view_loss_ratio_by_category
            ORDER BY loss_ratio_pct DESC
            """,
            connection,
        )
        monthly_premium_summary = pd.read_sql_query(
            """
            SELECT month, premium_due, premium_collected
            FROM monthly_premium_summary
            ORDER BY month
            """,
            connection,
        )
        monthly_collection_rate = pd.read_sql_query(
            """
            SELECT month, collection_rate_pct
            FROM monthly_collection_rate
            ORDER BY month
            """,
            connection,
        )
        monthly_claim_summary = pd.read_sql_query(
            """
            SELECT month, total_claims
            FROM monthly_claim_summary
            ORDER BY month
            """,
            connection,
        )

        if not monthly_premium_summary.empty:
            month_labels = monthly_premium_summary["month"].tolist()
            monthly_claim_summary = (
                monthly_claim_summary.set_index("month")
                .reindex(month_labels, fill_value=0)
                .rename_axis("month")
                .reset_index()
            )

    return (
        metrics,
        latest_load_timestamp,
        policies_by_region,
        policies_by_product,
        policy_status,
        policy_risk_bands,
        premium_by_product,
        premium_by_region,
        claims_by_category,
        claims_by_status,
        quality_checks,
        loss_ratio_by_category,
        monthly_premium_summary,
        monthly_collection_rate,
        monthly_claim_summary,
    )


@st.cache_data(ttl="5m")
def load_predictive_data(
    metrics_mtime_ns: int,
    predictions_mtime_ns: int,
    source_file_mtimes_ns: tuple[int, ...],
) -> tuple[dict[str, float | int | str | dict[str, int]], pd.DataFrame]:
    del metrics_mtime_ns, predictions_mtime_ns

    metrics = json.loads(MODEL_METRICS_FILE.read_text(encoding="utf-8"))
    if not isinstance(metrics, dict):
        raise ValueError("Model metrics must be a JSON object.")

    required_metric_fields = {
        "accuracy",
        "balanced_accuracy",
        "roc_auc",
        "eligible_policies",
        "high_lapse_probability_threshold",
        "source_file_timestamps_ns",
    }
    missing_metric_fields = required_metric_fields.difference(metrics)
    if missing_metric_fields:
        raise ValueError(
            "Model metrics are missing fields: "
            + ", ".join(sorted(missing_metric_fields))
        )

    expected_source_timestamps = {
        path.name: timestamp
        for path, timestamp in zip(
            MODEL_SOURCE_FILES,
            source_file_mtimes_ns,
            strict=True,
        )
    }
    if metrics.get("source_file_timestamps_ns") != expected_source_timestamps:
        raise ValueError(
            "Model outputs are stale. Regenerate the data and rerun "
            "models/lapse_prediction.py."
        )

    threshold = metrics["high_lapse_probability_threshold"]
    if not isinstance(threshold, (int, float)) or not 0 <= threshold <= 1:
        raise ValueError("Model lapse-probability threshold must be between 0 and 1.")
    for metric_name in ("accuracy", "balanced_accuracy", "roc_auc"):
        value = metrics[metric_name]
        if not isinstance(value, (int, float)) or not 0 <= value <= 1:
            raise ValueError(f"Model metric {metric_name} must be between 0 and 1.")

    predictions = pd.read_csv(PREDICTIONS_FILE)
    required_prediction_columns = {
        "policy_id",
        "risk_band",
        "payment_frequency",
        "premium_income_ratio",
        "missed_payments",
        "lapse_probability",
    }
    missing_columns = required_prediction_columns.difference(predictions.columns)
    if missing_columns:
        raise ValueError(
            "Prediction data is missing columns: "
            + ", ".join(sorted(missing_columns))
        )
    if predictions["policy_id"].duplicated().any():
        raise ValueError("Prediction data contains duplicate policy IDs.")
    if len(predictions) != metrics["eligible_policies"]:
        raise ValueError(
            "Prediction count does not match the model's eligible policy count."
        )
    for column in (
        "premium_income_ratio",
        "missed_payments",
        "lapse_probability",
    ):
        predictions[column] = pd.to_numeric(predictions[column], errors="raise")
    if (
        predictions["lapse_probability"].isna().any()
        or not predictions["lapse_probability"].between(0, 1).all()
    ):
        raise ValueError("Lapse probabilities must be between 0 and 1.")

    return metrics, predictions


def format_number(value: float | int | None, decimal_places: int = 2) -> str:
    if value is None or pd.isna(value):
        return "—"
    return f"{float(value):,.{decimal_places}f}"


st.set_page_config(
    page_title="InsureAnalytics Fiji | Executive Dashboard",
    page_icon=":material/monitoring:",
    layout="wide",
)

st.title("InsureAnalytics Fiji")

try:
    (
        metrics,
        latest_load_timestamp,
        policies_by_region,
        policies_by_product,
        policy_status,
        policy_risk_bands,
        premium_by_product,
        premium_by_region,
        claims_by_category,
        claims_by_status,
        quality_checks,
        loss_ratio_by_category,
        monthly_premium_summary,
        monthly_collection_rate,
        monthly_claim_summary,
    ) = load_dashboard_data(DB_FILE.stat().st_mtime_ns)
except (OSError, sqlite3.Error, pd.errors.DatabaseError) as error:
    st.error(f"Unable to load dashboard data: {error}")
    st.stop()

dashboard_refreshed_at = datetime.now().astimezone()
predictive_metrics = None
predictive_predictions = None
predictive_error = None

try:
    source_file_mtimes_ns = tuple(
        path.stat().st_mtime_ns for path in MODEL_SOURCE_FILES
    )
    predictive_metrics, predictive_predictions = load_predictive_data(
        MODEL_METRICS_FILE.stat().st_mtime_ns,
        PREDICTIONS_FILE.stat().st_mtime_ns,
        source_file_mtimes_ns,
    )
except (OSError, json.JSONDecodeError, pd.errors.ParserError, ValueError) as error:
    predictive_error = str(error)

if latest_load_timestamp is None:
    st.info("Data as at: No ETL load has been recorded.")
else:
    try:
        data_as_at = datetime.fromisoformat(
            latest_load_timestamp
        ).astimezone()
    except ValueError as error:
        st.error(f"Invalid ETL load timestamp: {error}")
        st.stop()
    st.info(f"Data as at: {data_as_at:%d %b %Y %I:%M:%S %p}")

st.caption(
    f"Dashboard refreshed: {dashboard_refreshed_at:%d %b %Y %I:%M:%S %p}"
)
st.subheader("Executive dashboard")
st.caption(
    "Policy and claims snapshot from the governed SQLite views. "
    "Monetary amounts use source units; no currency code is provided."
)

metric_columns = st.columns(4, border=True)
metric_columns[0].metric(
    "Total premium collected",
    format_number(metrics["total_premium"]),
    help="Sum of premium payment amounts recorded as received.",
)
metric_columns[1].metric(
    "Collection rate",
    f"{format_number(metrics['collection_rate'])}%",
    help="Premium received divided by premium due.",
)
metric_columns[2].metric(
    "Active policies",
    format_number(metrics["active_policies"], decimal_places=0),
    help="Number of policies assigned the generated Active outcome.",
)
metric_columns[3].metric(
    "Claims count",
    format_number(metrics["total_claims"], decimal_places=0),
    help="Total number of recorded claims.",
)

st.divider()
with st.container(border=True):
    st.subheader("Executive insights")
    executive_insights = []

    collection_rate = metrics["collection_rate"]
    if collection_rate is not None and not pd.isna(collection_rate):
        executive_insights.append(
            f"Collections equal {format_number(collection_rate)}% of premium due "
            "in the current snapshot."
        )

    if not policy_status.empty:
        total_policies = int(policy_status["total"].sum())
        active_policies = int(
            policy_status.loc[
                policy_status["policy_status"] == "Active",
                "total",
            ].sum()
        )
        if total_policies:
            active_share = active_policies * 100 / total_policies
            executive_insights.append(
                f"Active policies represent {format_number(active_share)}% of "
                f"the portfolio ({active_policies:,} of {total_policies:,})."
            )

    if not premium_by_product.empty:
        highest_premium_product = premium_by_product.iloc[0]
        executive_insights.append(
            f"{highest_premium_product['product_name']} has the highest average "
            f"annual premium ({format_number(highest_premium_product['average_premium'])} "
            "source units)."
        )

    if not loss_ratio_by_category.empty:
        highest_category_loss_ratio = loss_ratio_by_category.iloc[0]
        category_loss_ratio = highest_category_loss_ratio["loss_ratio_pct"]
        if pd.notna(category_loss_ratio):
            executive_insights.append(
                f"{highest_category_loss_ratio['claim_category']} has the highest "
                f"category loss ratio ({format_number(category_loss_ratio)}%)."
            )
            if category_loss_ratio > 100:
                executive_insights.append(
                    "Its recorded claims amount exceeds collected premium in that "
                    "category; the claims numerator includes Approved claims."
                )

    if not policies_by_region.empty:
        leading_region = policies_by_region.iloc[0]
        executive_insights.append(
            f"{leading_region['customer_region']} has the largest policy count "
            f"({int(leading_region['policies']):,})."
        )

    loss_ratio = metrics["loss_ratio"]
    if loss_ratio is not None and not pd.isna(loss_ratio):
        executive_insights.append(
            f"The recorded loss ratio is {format_number(loss_ratio)}%; the "
            "claims numerator includes Paid and Approved claim statuses."
        )

    if executive_insights:
        st.markdown(
            "\n".join(f"- {insight}" for insight in executive_insights)
        )
    else:
        st.info("Executive insights are unavailable for the current snapshot.")

st.divider()
st.subheader("Predictive analytics")
if predictive_error is not None:
    st.info(
        "Run the data generator and models/lapse_prediction.py to create current "
        f"predictive outputs. Details: {predictive_error}",
        title="Predictive outputs unavailable",
    )
else:
    assert predictive_metrics is not None
    assert predictive_predictions is not None
    high_probability_threshold = float(
        predictive_metrics["high_lapse_probability_threshold"]
    )
    high_probability_policies = predictive_predictions.loc[
        predictive_predictions["lapse_probability"]
        >= high_probability_threshold
    ]
    critical_risk_policies = predictive_predictions.loc[
        predictive_predictions["risk_band"] == "Critical"
    ]

    predictive_kpis = st.columns(4, border=True)
    predictive_kpis[0].metric(
        "Model accuracy",
        f"{float(predictive_metrics['accuracy']) * 100:.1f}%",
        help=(
            "Accuracy from stratified 5-fold cross-validation. Balanced accuracy is "
            f"{float(predictive_metrics['balanced_accuracy']) * 100:.1f}%."
        ),
    )
    predictive_kpis[1].metric(
        "ROC AUC",
        f"{float(predictive_metrics['roc_auc']):.3f}",
        help="ROC AUC from stratified 5-fold cross-validation.",
    )
    predictive_kpis[2].metric(
        f"High lapse probability (>={high_probability_threshold:.0%})",
        format_number(len(high_probability_policies), decimal_places=0),
        help=(
            "Count of scored policies with a model probability at or above "
            f"{high_probability_threshold:.0%}."
        ),
    )
    predictive_kpis[3].metric(
        "Critical risk band",
        format_number(len(critical_risk_policies), decimal_places=0),
        help="Count in the generator's rule-based Critical risk band.",
    )

    st.caption(
        "Metrics use stratified 5-fold cross-validation, and each portfolio "
        "probability is out-of-fold (its policy was excluded from that model's "
        "training). These synthetic outputs are not calibrated for real customer "
        "decisions."
    )

    if high_probability_policies.empty:
        st.info(
            "No policies currently meet the "
            f"{high_probability_threshold:.0%} lapse-probability threshold."
        )
    else:
        high_risk_count = len(high_probability_policies)
        association_counts = [
            (
                "monthly payment frequency",
                int(
                    high_probability_policies["payment_frequency"]
                    .eq("Monthly")
                    .sum()
                ),
            ),
            (
                "premium burden above 8% of income",
                int(
                    high_probability_policies["premium_income_ratio"]
                    .gt(0.08)
                    .sum()
                ),
            ),
            (
                "two or more missed payments",
                int(
                    high_probability_policies["missed_payments"]
                    .ge(2)
                    .sum()
                ),
            ),
        ]
        association_summary = "; ".join(
            f"{label}: {count} ({count / high_risk_count:.0%})"
            for label, count in association_counts
        )
        st.info(
            f"{high_risk_count:,} policies have a synthetic lapse probability "
            f"of at least {high_probability_threshold:.0%}. Within this group, "
            f"{association_summary}. "
            "Consider retention outreach with human review.",
            title="Predictive insight",
        )

        table_columns = [
            "policy_id",
            "risk_band",
            "lapse_probability",
        ]
        high_risk_table = (
            high_probability_policies[table_columns]
            .sort_values("lapse_probability", ascending=False)
            .head(20)
            .rename(
                columns={
                    "policy_id": "Policy ID",
                    "risk_band": "Risk band",
                    "lapse_probability": "Lapse probability",
                }
            )
        )
        st.caption(
            f"Showing the 20 highest-scoring policies of {high_risk_count:,} "
            f"above the {high_probability_threshold:.0%} threshold."
        )
        st.dataframe(
            high_risk_table,
            column_config={
                "Lapse probability": st.column_config.NumberColumn(
                    format="percent",
                ),
            },
            hide_index=True,
            alt="Policies with the highest synthetic lapse probabilities",
        )

st.divider()
st.subheader("Policy portfolio")
st.caption(
    "Risk bands are rule-based synthetic scores, not calibrated lapse probabilities. "
    "A synthetic regional adjustment affects these scores only; region does not "
    "affect payment outcomes or model inputs."
)

status_column, region_column, product_column, risk_band_column = st.columns(4)

with status_column:
    with st.container(border=True):
        st.subheader("Policy status")
        if policy_status.empty:
            st.info("No policy status records are available.")
        else:
            status_chart = px.pie(
                policy_status,
                names="policy_status",
                values="total",
                hole=0.4,
                labels={
                    "policy_status": "Status",
                    "total": "Policies",
                },
            )
            status_chart.update_traces(textposition="inside", textinfo="label+percent")
            status_chart.update_layout(
                height=360,
                margin=dict(l=20, r=20, t=20, b=20),
                legend_title_text="Policy status",
            )
            st.plotly_chart(
                status_chart,
                width="stretch",
                alt=(
                    "Distribution of Active, At Risk, Watch, and Lapsed policies."
                ),
            )

with region_column:
    with st.container(border=True):
        st.subheader("Policies by region")
        if policies_by_region.empty:
            st.info("No policy records are available by region.")
        else:
            region_chart = px.bar(
                policies_by_region,
                x="customer_region",
                y="policies",
                text="policies",
                labels={
                    "customer_region": "Region",
                    "policies": "Policies",
                },
            )
            region_chart.update_layout(
                height=360,
                margin=dict(l=20, r=20, t=20, b=20),
                xaxis_title=None,
                yaxis_title="Policies",
                showlegend=False,
            )
            st.plotly_chart(
                region_chart,
                width="stretch",
                alt="Number of policies in each Fiji region.",
            )

with product_column:
    with st.container(border=True):
        st.subheader("Policies by product")
        if policies_by_product.empty:
            st.info("No policy records are available by product.")
        else:
            product_chart = px.bar(
                policies_by_product,
                x="product_name",
                y="policy_count",
                text="policy_count",
                labels={
                    "product_name": "Product",
                    "policy_count": "Policies",
                },
            )
            product_chart.update_layout(
                height=360,
                margin=dict(l=20, r=20, t=20, b=20),
                xaxis_title=None,
                yaxis_title="Policies",
                showlegend=False,
            )
            st.plotly_chart(
                product_chart,
                width="stretch",
                alt="Number of policies for each insurance product.",
            )

with risk_band_column:
    with st.container(border=True):
        st.subheader("Policies by risk band")
        if policy_risk_bands.empty:
            st.info("No policy risk scores are available.")
        else:
            risk_band_chart = px.bar(
                policy_risk_bands,
                x="risk_band",
                y="total",
                text="total",
                category_orders={
                    "risk_band": ["Low", "Medium", "High", "Critical"],
                },
                labels={
                    "risk_band": "Synthetic risk band",
                    "total": "Policies",
                },
            )
            risk_band_chart.update_layout(
                height=360,
                margin=dict(l=20, r=20, t=20, b=20),
                xaxis_title=None,
                yaxis_title="Policies",
                showlegend=False,
            )
            st.plotly_chart(
                risk_band_chart,
                width="stretch",
                alt="Policy counts by rule-based synthetic risk band.",
            )

st.divider()
st.subheader("Premium performance")
st.caption(
    "Premium by region is total annual policy premium; premium by product is "
    "average annual premium. Amounts use source units."
)

premium_product_column, premium_region_column = st.columns(2)

with premium_product_column:
    with st.container(border=True):
        st.subheader("Average annual premium by product")
        if premium_by_product.empty:
            st.info("No premium records are available by product.")
        else:
            premium_product_chart = px.bar(
                premium_by_product,
                x="average_premium",
                y="product_name",
                text="average_premium",
                orientation="h",
                labels={
                    "average_premium": "Average annual premium",
                    "product_name": "Product",
                },
            )
            premium_product_chart.update_traces(
                texttemplate="%{x:,.2f}",
                textposition="outside",
            )
            premium_product_chart.update_layout(
                height=360,
                margin=dict(l=20, r=60, t=20, b=20),
                xaxis_title="Average annual premium",
                yaxis_title=None,
                showlegend=False,
            )
            st.plotly_chart(
                premium_product_chart,
                width="stretch",
                alt="Average annual policy premium for each insurance product.",
            )

with premium_region_column:
    with st.container(border=True):
        st.subheader("Annual premium by region")
        if premium_by_region.empty:
            st.info("No premium records are available by region.")
        else:
            premium_region_chart = px.bar(
                premium_by_region,
                x="total_annual_premium",
                y="customer_region",
                text="total_annual_premium",
                orientation="h",
                labels={
                    "total_annual_premium": "Annual premium",
                    "customer_region": "Region",
                },
            )
            premium_region_chart.update_traces(
                texttemplate="%{x:,.2f}",
                textposition="outside",
            )
            premium_region_chart.update_layout(
                height=360,
                margin=dict(l=20, r=60, t=20, b=20),
                xaxis_title="Annual premium",
                yaxis_title=None,
                showlegend=False,
            )
            st.plotly_chart(
                premium_region_chart,
                width="stretch",
                alt="Total annual policy premium across Fiji regions.",
            )

st.divider()
st.subheader("Claims and risk")

claims_category_column, claims_status_column, loss_ratio_column = st.columns(3)

with claims_category_column:
    with st.container(border=True):
        st.subheader("Claims by category")
        if claims_by_category.empty:
            st.info("No claims are available by category.")
        else:
            claims_category_chart = px.bar(
                claims_by_category,
                x="claim_category",
                y="total_claims",
                text="total_claims",
                labels={
                    "claim_category": "Category",
                    "total_claims": "Claims",
                },
            )
            claims_category_chart.update_layout(
                height=360,
                margin=dict(l=20, r=20, t=20, b=20),
                xaxis_title=None,
                yaxis_title="Claims",
                showlegend=False,
            )
            st.plotly_chart(
                claims_category_chart,
                width="stretch",
                alt="Number of claims for each product category.",
            )

with claims_status_column:
    with st.container(border=True):
        st.subheader("Claims by status")
        if claims_by_status.empty:
            st.info("No claims are available by status.")
        else:
            claims_status_chart = px.bar(
                claims_by_status,
                x="claim_status",
                y="total",
                text="total",
                labels={
                    "claim_status": "Status",
                    "total": "Claims",
                },
            )
            claims_status_chart.update_layout(
                height=360,
                margin=dict(l=20, r=20, t=20, b=20),
                xaxis_title=None,
                yaxis_title="Claims",
                showlegend=False,
            )
            st.plotly_chart(
                claims_status_chart,
                width="stretch",
                alt="Number of claims at each processing status.",
            )

with loss_ratio_column:
    with st.container(border=True):
        st.subheader("Loss ratio")
        st.metric(
            "Claims amount / premium collected",
            f"{format_number(metrics['loss_ratio'])}%",
            help="Claims amount recorded in amount_paid divided by premium collected.",
        )
        st.caption(
            "The generated amount_paid field includes both Paid and Approved claims."
        )

st.divider()
st.subheader("Monthly trend analytics")
st.caption(
    "Premium due and collection rate are grouped by scheduled due month, so missed "
    "payments remain in the collection-rate denominator. Claims are grouped by "
    "claim date."
)

monthly_premium_column, monthly_collection_column = st.columns(2)

with monthly_premium_column:
    with st.container(border=True):
        st.subheader("Premium due and collected")
        if monthly_premium_summary.empty:
            st.info("No monthly premium records are available.")
        else:
            monthly_premium_chart = px.line(
                monthly_premium_summary,
                x="month",
                y=["premium_due", "premium_collected"],
                markers=True,
                labels={
                    "month": "Due month",
                    "value": "Premium (source units)",
                    "variable": "Premium measure",
                },
            )
            monthly_premium_chart.update_layout(
                height=360,
                margin=dict(l=20, r=20, t=20, b=20),
                xaxis_title="Due month",
                yaxis_title="Premium (source units)",
                legend_title_text=None,
            )
            st.plotly_chart(
                monthly_premium_chart,
                width="stretch",
                alt="Monthly premium due and premium collected, grouped by payment due month.",
            )

with monthly_collection_column:
    with st.container(border=True):
        st.subheader("Monthly collection rate")
        if monthly_collection_rate.empty:
            st.info("No monthly collection-rate records are available.")
        else:
            monthly_collection_chart = px.line(
                monthly_collection_rate,
                x="month",
                y="collection_rate_pct",
                markers=True,
                labels={
                    "month": "Due month",
                    "collection_rate_pct": "Collection rate",
                },
            )
            monthly_collection_chart.update_layout(
                height=360,
                margin=dict(l=20, r=20, t=20, b=20),
                xaxis_title="Due month",
                yaxis_title="Collection rate",
                yaxis=dict(ticksuffix="%"),
                showlegend=False,
            )
            st.plotly_chart(
                monthly_collection_chart,
                width="stretch",
                alt="Monthly collection rate calculated from amounts collected divided by amounts due.",
            )

with st.container(border=True):
    st.subheader("Monthly claims")
    if monthly_claim_summary.empty:
        st.info("No monthly claims records are available.")
    else:
        monthly_claim_chart = px.line(
            monthly_claim_summary,
            x="month",
            y="total_claims",
            markers=True,
            labels={
                "month": "Claim month",
                "total_claims": "Claims",
            },
        )
        monthly_claim_chart.update_layout(
            height=360,
            margin=dict(l=20, r=20, t=20, b=20),
            xaxis_title="Claim month",
            yaxis_title="Claims",
            yaxis_rangemode="tozero",
            showlegend=False,
        )
        st.plotly_chart(
            monthly_claim_chart,
            width="stretch",
            alt="Monthly number of claims grouped by claim date.",
        )

st.divider()
st.subheader("Data quality centre")
st.caption(
    "The score is the unweighted share of configured checks that pass. "
    "Timeliness requires the latest successful ETL load to be within 24 hours."
)

st.markdown("**Records in the latest database load**")
record_count_columns = st.columns(5)
record_counts = (
    ("Customers", metrics["customer_records"]),
    ("Products", metrics["product_records"]),
    ("Policies", metrics["policy_records"]),
    ("Payments", metrics["payment_records"]),
    ("Claims", metrics["total_claims"]),
)
for column, (label, count) in zip(record_count_columns, record_counts):
    column.metric(label, format_number(count, decimal_places=0))

if quality_checks.empty:
    st.warning("No data quality checks are available.")
else:
    total_checks = len(quality_checks)
    passed_checks = int(quality_checks["passed"].sum())
    quality_score = passed_checks * 100 / total_checks

    def total_failures(dimension: str) -> int:
        failures = quality_checks.loc[
            quality_checks["quality_dimension"] == dimension,
            "failures",
        ].fillna(0)
        return int(failures.sum())

    def check_failures(check_name: str) -> int:
        failures = quality_checks.loc[
            quality_checks["check_name"] == check_name,
            "failures",
        ].fillna(0)
        return int(failures.sum())

    freshness_check = quality_checks.loc[
        quality_checks["quality_dimension"] == "Timeliness",
        "passed",
    ]
    freshness_status = (
        "Current"
        if not freshness_check.empty and int(freshness_check.iloc[0])
        else "Stale"
    )

    quality_score_column, passed_column, freshness_column = st.columns(3)
    quality_score_column.metric(
        "Quality score",
        f"{quality_score:.1f}%",
        help="Passed checks divided by all configured checks; each check has equal weight.",
    )
    passed_column.metric(
        "Checks passed",
        f"{passed_checks} / {total_checks}",
    )
    freshness_column.metric("Data freshness", freshness_status)

    (
        missing_column,
        duplicate_column,
        orphan_column,
        invalid_column,
        consistency_column,
    ) = st.columns(5)
    missing_column.metric(
        "Null / missing values",
        format_number(total_failures("Completeness"), decimal_places=0),
    )
    duplicate_column.metric(
        "Duplicate policies",
        format_number(check_failures("Duplicate policy IDs"), decimal_places=0),
    )
    orphan_column.metric(
        "Orphan payments",
        format_number(
            check_failures("Orphan payment references"),
            decimal_places=0,
        ),
    )
    invalid_column.metric(
        "Invalid records",
        format_number(total_failures("Validity"), decimal_places=0),
    )
    consistency_column.metric(
        "Consistency rule failures",
        format_number(total_failures("Consistency"), decimal_places=0),
        help="Sum of failed consistency checks; one record may fail multiple checks.",
    )

    quality_table = quality_checks.assign(
        result=quality_checks["passed"].map({1: "Pass", 0: "Fail"})
    ).rename(
        columns={
            "quality_dimension": "Dimension",
            "check_name": "Check",
            "failures": "Failures",
            "records_checked": "Records / values checked",
            "result": "Result",
        }
    )
    st.dataframe(
        quality_table[
            ["Dimension", "Check", "Failures", "Records / values checked", "Result"]
        ],
        width="stretch",
        hide_index=True,
    )
