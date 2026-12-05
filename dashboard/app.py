import streamlit as st

page = st.navigation(
    [
        st.Page(
            "app_pages/executive_dashboard.py",
            title="Executive dashboard",
            icon=":material/dashboard:",
            help=(
                "Portfolio KPIs and synthetic predictive analytics for policy, "
                "premium, claims, and risk."
            ),
        ),
        st.Page(
            "app_pages/risk_segmentation.py",
            title="Risk segmentation",
            icon=":material/assessment:",
            help=(
                "Policy-level risk segments, retention actions, and the highest "
                "priority synthetic lapse risks."
            ),
        ),
        st.Page(
            "app_pages/retention_intelligence.py",
            title="Retention intelligence",
            icon=":material/support_agent:",
            help=(
                "Prioritize High and Critical Risk policies by annual premium "
                "exposure and transparent retention action."
            ),
        ),
        st.Page(
            "app_pages/customer_value_centre.py",
            title="Customer value",
            icon=":material/diamond:",
            help=(
                "Explore customer lifetime value, risk-adjusted future value, "
                "and value-based retention priorities."
            ),
        ),
    ],
    position="sidebar",
)
page.run()
