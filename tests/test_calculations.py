import json
from pathlib import Path

import pandas as pd
import pytest

from lab.calculations import (
    GROUPS,
    break_even,
    breakdown,
    comparison,
    fold_results,
    policy_summary,
    wilson,
)

ROOT = Path(__file__).resolve().parents[1]
AUDIT = json.loads((ROOT / "audit_results.json").read_text())


def test_costs_use_exact_prevalence():
    costs, best = policy_summary(AUDIT["test_prevalence"], 0.20, 5, 1)
    assert list(costs.values()) == pytest.approx([1.29375, 1.18325, 0.74125])
    assert best == ["Contact everyone"]
    assert break_even(5, 1) == pytest.approx(1 / 6)


def test_cost_ties_and_extremes():
    assert break_even(0, 0) is None
    for p, m, u in [(1 / 6, 5, 1), (0.26, 0, 0), (1, 0, 5), (0, 5, 0)]:
        assert len(policy_summary(p, 0.3, m, u)[1]) == 3
    assert policy_summary(0, 0, 5, 1)[1] == ["Contact nobody", "Random contact"]
    assert policy_summary(1, 1, 5, 1)[1] == ["Random contact", "Contact everyone"]


def test_wilson():
    assert wilson(5, 10) == pytest.approx((0.23659309, 0.76340691))
    assert wilson(0, 10)[0] == 0 and wilson(10, 10)[1] == 1
    with pytest.raises(ValueError):
        wilson(0, 0)


@pytest.mark.parametrize(
    "n,positive,flag",
    [(99, 50, True), (100, 9, True), (100, 91, True), (100, 90, False)],
)
def test_small_groups(n, positive, flag):
    frame = pd.DataFrame(
        {"country": "X", "is_churned": [1] * positive + [0] * (n - positive)}
    )
    result = breakdown(frame, "Market", "test")
    assert result.note[0] == ("Small sample" if flag else "")


def test_exports_match_source():
    data = pd.read_csv(ROOT / "spotify_churn_dataset.csv")
    for dimension, col in GROUPS.items():
        rows = breakdown(data, dimension, AUDIT["dataset_sha256"])
        assert set(GROUPS.values()).intersection(rows.columns) == {col}
        assert rows.churners.sum() == 2071 and rows.total.sum() == 8000
        assert not rows.note.any()
        assert (rows.lower < rows.rate).all() and (rows.rate < rows.upper).all()
        assert (rows.dataset_sha256 == AUDIT["dataset_sha256"]).all()
    folds = fold_results(AUDIT)
    assert len(folds) == 15 and (folds.validity == "Invalid").sum() == 5
    assert folds.roc_auc[14] == AUDIT["development_cv"]["before_cv"]["folds"][-1]


def test_improvement_sign_and_interpretation():
    rows = list(comparison(AUDIT))
    assert rows[2][3] == rows[2][2] - rows[2][1]
    assert all(r[-2:] == ("Model worse", "Improvement not established") for r in rows)
    h = dict(
        AUDIT["holdout"], ap_improvement_ci=[0, 0.01], brier_improvement_ci=[0.01, 0.02]
    )
    changed = list(comparison(dict(AUDIT, holdout=h)))
    assert changed[1][-1] == "Improvement not established"
    assert changed[2][-1] == "Improvement established"
