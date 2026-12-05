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
    ],
    position="sidebar",
)
page.run()
