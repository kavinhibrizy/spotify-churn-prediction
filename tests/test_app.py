"""Check the Streamlit entry point and the contract between Python and the views."""

from pathlib import Path
from unittest.mock import patch

import pytest
from streamlit.testing.v1 import AppTest

from lab.dashboard import report_data
from lab.evidence import EvidenceError, load_report

ROOT = Path(__file__).resolve().parents[1]


def run():
    return AppTest.from_file(str(ROOT / "app.py"), default_timeout=20).run()


def test_mount_and_navigation():
    app = run()
    assert not app.exception and not app.error and not app.warning
    (component,) = app.get("bidi_component")
    assert component.proto.component_name == "churn_study"
    for view in ["home", "predict", "science", "leak", "evidence", "costs", "cohort"]:
        assert f'data-id="{view}"' in component.proto.html_content
    assert (
        "Do not use this model to target individuals." in component.proto.html_content
    )
    assert "/* PANELS */" not in component.proto.js_content


def test_missing_evidence_stops_mount():
    with patch(
        "lab.dashboard.report_data", side_effect=EvidenceError("Missing inputs.")
    ):
        app = run()
    assert "Missing inputs" in app.error[0].value
    assert not app.get("bidi_component")


@pytest.fixture(scope="module")
def data():
    return report_data(ROOT)


def test_holdout_and_cost_inputs(data):
    audit, _ = load_report(ROOT)
    scores = data["evidence"]["scores"]
    assert [row["name"] for row in scores] == [
        "ROC-AUC",
        "Average precision",
        "Brier loss",
    ]
    assert scores[0]["bounds"] == audit["holdout"]["auc_ci"]
    assert scores[1]["bounds"] == audit["holdout"]["ap_improvement_ci"]
    assert scores[2]["better"] == "Lower"
    assert all(row["lo"] < 0 < row["hi"] for row in scores)
    assert data["costs"]["prevalence"] == audit["test_prevalence"] == 0.25875


def test_cohort_data_matches_csv(data):
    _, frame = load_report(ROOT)
    rows = data["cohort"]["rows"]
    labels = data["cohort"]["labels"]
    assert len(rows) == len(frame) == 8000
    assert set(labels) == {"c", "p", "d"}
    for (c, p, d, age, skip, flag), original in zip(
        rows, frame.itertuples(), strict=True
    ):
        assert (labels["c"][c], labels["p"][p], labels["d"][d], age, skip, flag) == (
            original.country,
            original.subscription_type,
            original.device_type,
            original.age,
            original.skip_rate,
            original.is_churned,
        )
