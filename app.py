"""Run with streamlit run app.py from the repository root."""

import streamlit as st

from lab.dashboard import ROOT, report_data, study
from lab.evidence import EvidenceError

st.set_page_config(page_title="Churn Reliability Lab", layout="wide")
st.html("""<style>
[data-testid="stMainBlockContainer"] {
    padding: 3.25rem 0 2rem;
    max-width: 100%;
}
</style>""")
try:
    report = report_data(ROOT)
except EvidenceError as error:
    st.error(f"{error} Check the CSV, saved audit and notebook before restarting.")
    st.stop()
study(data=report, key="churn_lab")
