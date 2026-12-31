"""Streamlit entry point for the Churn Reliability Lab."""

from pathlib import Path

import streamlit as st

from lab.evidence import EvidenceError, load_report
from lab.views import costs, evidence, explore, leakage

ROOT = Path(__file__).resolve().parent
st.set_page_config(page_title="Churn Reliability Lab", layout="wide")
st.html(ROOT / "assets/app.css")
try:
    audit, data = load_report(ROOT)
except EvidenceError as error:
    st.error(
        f"{error} Check the source files and run python leakage_audit.py to rebuild the audit."
    )
    st.stop()

with st.container(key="navigation"):
    brand, menu, source = st.columns([4, 6, 3], vertical_alignment="center")
    with brand:
        st.html(
            '<h1 class="brand"><span class="meter" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i></span>Churn Reliability Lab</h1>'
        )
    with menu:
        view = st.segmented_control(
            "Report view",
            ["Explore", "Leakage", "Evidence", "Costs"],
            default="Explore",
            key="view",
            width="stretch",
            required=True,
            label_visibility="collapsed",
        )
    with source:
        st.html(
            f'<a class="source" href="https://github.com/kavinhibrizy/spotify-churn-prediction" target="_blank" rel="noopener noreferrer">{audit["rows"]:,} records <span>GitHub ↗</span></a>'
        )

if view == "Explore":
    explore.render(audit, data, ROOT)
elif view == "Evidence":
    evidence.render(audit, data, ROOT / "assets")
elif view == "Costs":
    costs.render(audit)
else:
    leakage.render(audit)

st.html(
    '<div class="foot">Spotify-like research data. Source and observation dates are unverified.</div>'
)
