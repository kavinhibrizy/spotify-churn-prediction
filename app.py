"""Portfolio demo: historical churn evaluation and reproducible leakage audit."""
import hashlib
import json
from pathlib import Path

import pandas as pd
import streamlit as st

from leakage_audit import policy_cost

ROOT = Path(__file__).resolve().parent
st.set_page_config(page_title="Churn Reliability Lab", page_icon="🎧", layout="wide")
st.title("Churn Reliability Lab")
st.caption("SPOTIFY-LIKE DATASET  /  MODEL VALIDATION CASE STUDY")
st.warning("Research only. The available features have not demonstrated useful predictive discrimination. Do not use this model to target individuals.")

try:
    audit = json.loads((ROOT / "audit_results.json").read_text(encoding="utf-8"))
    digest = hashlib.sha256((ROOT / "spotify_churn_dataset.csv").read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    if digest != audit["dataset_sha256"]:
        st.error("Audit results are stale for this dataset. Run python leakage_audit.py from the repository.")
        st.stop()
except (OSError, ValueError, KeyError):
    st.error("Audit results unavailable. Run python leakage_audit.py from the repository.")
    st.stop()

evidence, leakage, decisions = st.tabs(["Model evidence", "Leakage experiment", "Decision simulator"])

with evidence:
    st.subheader("Independent holdout")
    h = audit["holdout"]
    a, b, c, d = st.columns(4)
    a.metric("Test ROC-AUC", f"{h['roc_auc']:.3f}")
    b.metric("Average precision", f"{h['average_precision']:.3f}")
    c.metric("Test churn rate", f"{audit['test_prevalence']:.1%}")
    d.metric("Test records", f"{audit['test_rows']:,}")
    st.write(f"Bootstrap 95% interval: {h['auc_ci'][0]:.3f}–{h['auc_ci'][1]:.3f}. A constant prior has ROC-AUC 0.500 and average precision equal to prevalence.")
    st.dataframe(pd.DataFrame([
        {"Metric": "ROC-AUC (higher)", "Model": h["roc_auc"], "Prior baseline": .5},
        {"Metric": "Average precision (higher)", "Model": h["average_precision"], "Prior baseline": audit["test_prevalence"]},
        {"Metric": "Brier (lower)", "Model": h["brier"], "Prior baseline": h["prior_brier"]},
    ]).set_index("Metric").round(4), use_container_width=True)
    st.markdown("### Evidence from the archived notebook")
    st.caption("Separate historical run: test ROC-AUC 0.496, bootstrap interval [0.464, 0.527], label-shuffle p = 0.188. The notebook's tuning and 100-permutation test are preserved.")
    for filename, label in [("null-test.png", "Label-shuffle null distribution"), ("roc-pr-curves.png", "Held-out ROC and precision–recall")]:
        image = ROOT / "assets" / filename
        if image.exists():
            st.image(str(image), caption=label, use_container_width=True)
    st.info("A future candidate needs a prospective label and features observed before prediction, then independent validation and evidence of improvement over a simple decision policy.")

with leakage:
    st.subheader("What happens when the validation split comes too late?")
    st.caption(f"Seed {audit['seed']} · {audit['development_rows']:,} development records · 5 folds · {audit['forest_trees']} trees per forest")
    labels = {"no_resampling": "No resampling (valid)", "in_fold": "Interpolation inside fold (valid)", "before_cv": "Before CV (invalid)"}
    rows = [{"Protocol": labels[key], "Mean ROC-AUC": value["mean"], "Fold SD": value["std"]}
            for key, value in audit["development_cv"].items()]
    st.bar_chart(pd.DataFrame(rows).set_index("Protocol")["Mean ROC-AUC"])
    st.dataframe(pd.DataFrame(rows).round(4), hide_index=True, use_container_width=True)
    st.error("The before-CV score is invalid for generalization. Synthetic training and validation points can share original observations. Validation there is also artificially balanced, unlike the real-user validation folds.")
    st.write("This controlled demonstration uses transparent five-neighbor SMOTE-style interpolation with a random forest. It is separate from the original notebook's reported ~0.82 and does not claim to recreate that exact experiment.")
    with st.expander("Fold-level scores and reproducibility"):
        st.dataframe(pd.DataFrame({labels[k]: v["folds"] for k, v in audit["development_cv"].items()}).round(4), use_container_width=True)
        st.json(audit["versions"])
        st.code("python leakage_audit.py")

with decisions:
    st.subheader("What if a retention team has different costs?")
    st.write("Explore expected classification cost under random targeting. This is an illustrative decision model, without evidence about the causal effect of an offer.")
    prevalence = st.slider("Churn prevalence", 0.0, 1.0, round(audit["test_prevalence"], 2), .01, format="%.2f")
    a, b = st.columns(2)
    missed = a.slider("Cost unit per missed churner", 0.0, 10.0, 5.0, .5)
    wasted = b.slider("Cost unit per unnecessary contact", 0.0, 10.0, 1.0, .5)
    rate = st.slider("Randomly contact this fraction of users", 0.0, 1.0, .20, .05)
    a, b, c = st.columns(3)
    a.metric("Contact nobody", f"{policy_cost(prevalence, 0, missed, wasted):.3f}")
    b.metric("Random contact", f"{policy_cost(prevalence, rate, missed, wasted):.3f}")
    c.metric("Contact everybody", f"{policy_cost(prevalence, 1, missed, wasted):.3f}")
    st.caption("Expected cost units per user. Assumes costs apply only to false negatives and false positives. Actual marketing ROI requires offer costs, incremental retention and an experiment.")
    st.line_chart(pd.DataFrame({"Contact fraction": [i / 20 for i in range(21)], "Expected cost per user": [policy_cost(prevalence, i / 20, missed, wasted) for i in range(21)]}).set_index("Contact fraction"))
