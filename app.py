"""Streamlit entry point for the Churn Reliability Lab."""

from pathlib import Path

import streamlit as st

from lab.evidence import EvidenceError, load_report
from lab.views import costs, evidence, leakage

ROOT = Path(__file__).resolve().parent
st.set_page_config(page_title="Churn Reliability Lab", layout="wide")
st.html(ROOT / "assets/app.css")
st.html("""
<div class="masthead">
  <h1><span class="meter" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i></span>Churn Reliability Lab</h1>
  <div class="verdict">Do not use this model to target individuals.</div>
  <div class="source">Spotify-like research data. Source and observation dates are unverified.</div>
</div>""")
try:
    audit, data = load_report(ROOT)
except EvidenceError as error:
    st.error(
        f"{error} Check the source files and run python leakage_audit.py to rebuild the audit."
    )
    st.stop()

view = st.segmented_control(
    "Report view",
    ["Leakage", "Evidence", "Costs"],
    default="Leakage",
    key="view",
    width="stretch",
    required=True,
    label_visibility="collapsed",
)
if view == "Evidence":
    evidence.render(audit, data, ROOT / "assets")
elif view == "Costs":
    costs.render(audit)
else:
    leakage.render(audit)
