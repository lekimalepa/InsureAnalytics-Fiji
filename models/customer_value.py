import numpy as np
import pandas as pd

RISK_SEGMENTS = ("Low Risk", "Medium Risk", "High Risk", "Critical Risk")
VALUE_RISK_MULTIPLIERS = {
    "Low Risk": 1.0,
    "Medium Risk": 0.8,
    "High Risk": 0.5,
    "Critical Risk": 0.25,
}
VALUE_SEGMENTS = ("Platinum", "Gold", "Silver", "Bronze")
RISK_SEGMENT_RANKS = {
    segment: rank for rank, segment in enumerate(RISK_SEGMENTS)
}


def customer_retention_action(value_segment: str, risk_segment: str) -> str:
    if value_segment == "Platinum":
        if risk_segment in ("High Risk", "Critical Risk"):
            return "Immediate Intervention"
        if risk_segment == "Medium Risk":
            return "Relationship Management"
        if risk_segment == "Low Risk":
            return "Standard Servicing"
    elif value_segment in VALUE_SEGMENTS:
        if risk_segment == "Critical Risk":
            return "Automated Retention"
        if risk_segment == "High Risk":
            return "Advisor Review"
        if risk_segment == "Medium Risk":
            return "Reminder Campaign"
        if risk_segment == "Low Risk":
            return "Standard Servicing"

    raise ValueError(
        f"Unsupported customer value/risk combination: "
        f"{value_segment!r}, {risk_segment!r}."
    )


def assign_customer_value_segments(customer_values: pd.Series) -> pd.Series:
    if customer_values.empty:
        raise ValueError("Customer value segments require at least one customer.")

    cutoffs = customer_values.quantile([0.90, 0.70, 0.40])
    return pd.Series(
        np.select(
            [
                customer_values.ge(cutoffs.loc[0.90]),
                customer_values.ge(cutoffs.loc[0.70]),
                customer_values.ge(cutoffs.loc[0.40]),
            ],
            VALUE_SEGMENTS[:3],
            default=VALUE_SEGMENTS[3],
        ),
        index=customer_values.index,
    )


def add_customer_value_fields(predictions: pd.DataFrame) -> pd.DataFrame:
    required_columns = {
        "customer_id",
        "customer_tenure_years",
        "annual_premium",
        "risk_segment",
    }
    missing_columns = required_columns.difference(predictions.columns)
    if missing_columns:
        raise ValueError(
            "Customer value inputs are missing required columns: "
            + ", ".join(sorted(missing_columns))
        )
    if predictions.empty:
        raise ValueError("Customer value inputs contain no scored policies.")

    result = predictions.copy()
    numeric_columns = ("annual_premium", "customer_tenure_years")
    for column in numeric_columns:
        result[column] = pd.to_numeric(result[column], errors="raise")

    if (
        result[["customer_id", "risk_segment", *numeric_columns]]
        .isna()
        .any()
        .any()
        or not np.isfinite(result[list(numeric_columns)].to_numpy()).all()
        or result[list(numeric_columns)].lt(0).any().any()
    ):
        raise ValueError("Customer value inputs contain missing or invalid values.")

    unknown_segments = set(result["risk_segment"]).difference(RISK_SEGMENTS)
    if unknown_segments:
        raise ValueError(
            "Customer value inputs contain unknown risk segments: "
            + ", ".join(sorted(unknown_segments))
        )

    inconsistent_tenure = (
        result.groupby("customer_id")["customer_tenure_years"].nunique().gt(1)
    )
    if inconsistent_tenure.any():
        raise ValueError("Customer tenure differs across policies for a customer.")

    result["customer_lifetime_value"] = (
        result["annual_premium"] * result["customer_tenure_years"]
    )
    result["future_portfolio_value"] = result["customer_lifetime_value"] * (
        result["risk_segment"].map(VALUE_RISK_MULTIPLIERS)
    )
    if not np.isfinite(
        result[["customer_lifetime_value", "future_portfolio_value"]].to_numpy()
    ).all():
        raise ValueError("Calculated customer values are not finite.")

    customer_values = result.groupby("customer_id")[
        "customer_lifetime_value"
    ].sum()
    customer_value_segments = assign_customer_value_segments(customer_values)
    risk_rank_by_customer = (
        result.assign(
            _risk_rank=result["risk_segment"].map(RISK_SEGMENT_RANKS)
        )
        .groupby("customer_id")["_risk_rank"]
        .max()
    )
    risk_segment_by_rank = {
        rank: segment for segment, rank in RISK_SEGMENT_RANKS.items()
    }
    customer_risk_segments = risk_rank_by_customer.map(risk_segment_by_rank)

    result["customer_value_segment"] = result["customer_id"].map(
        customer_value_segments
    )
    result["customer_risk_segment"] = result["customer_id"].map(
        customer_risk_segments
    )
    result["customer_recommended_action"] = [
        customer_retention_action(value_segment, risk_segment)
        for value_segment, risk_segment in zip(
            result["customer_value_segment"],
            result["customer_risk_segment"],
            strict=True,
        )
    ]
    return result
