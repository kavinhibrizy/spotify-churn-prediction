"""Streamlit component for the linked views of the churn study."""

from pathlib import Path

import pandas as pd
import streamlit as st

from lab.evidence import EvidenceError, load_report
from lab.views import costs, evidence, explore, leakage

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"


def asset(filename):
    return (ASSETS / filename).read_text(encoding="utf-8")


def panel(name):
    return f"<style>{asset(f'{name}.css')}</style>{asset(f'{name}.html')}"


def cohort_records(data):
    """Expose just the six public CSV fields needed for interactive filtering/export."""
    labels = {}
    rows = pd.DataFrame(index=data.index)
    for key, column in (
        ("c", "country"),
        ("p", "subscription_type"),
        ("d", "device_type"),
    ):
        codes, names = pd.factorize(data[column], sort=True)
        labels[key] = names.tolist()
        rows[column] = codes
    for col in ("age", "skip_rate", "is_churned"):
        rows[col] = data[col]
    return {
        "labels": labels,
        "rows": [list(row) for row in rows.itertuples(index=False, name=None)],
    }


def report_data(root):
    audit, frame = load_report(root)
    try:
        science = explore.payload(audit, frame, root)
    except (
        OSError,
        ValueError,
        TypeError,
        IndexError,
        KeyError,
        StopIteration,
    ) as error:
        raise EvidenceError(
            "Unable to read the saved notebook charts and model table."
        ) from error
    return {
        "explore": science,
        "leakage": leakage.render(audit),
        "evidence": evidence.render(audit, frame),
        "costs": costs.settings(audit),
        "cohort": cohort_records(frame),
        "predictions": audit["predictions"],
        "panels": {name: panel(name) for name in ("explore", "deck")},
    }


# All views share one component instance so chart interactions stay in the
# browser. Panel functions close over its scoped selectors and callbacks.
controllers = "\n".join(
    asset(f"{name}.js") for name in ("explore", "deck", "cohorts", "predict")
)
script = asset("study.js").replace("/* PANELS */", controllers)
study = st.components.v2.component(
    "churn_study",
    html=asset("study.html"),
    css=asset("app.css"),
    js=script,
)
