import json
from pathlib import Path

import pytest

from lab.evidence import EvidenceError, load_report

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture()
def files(tmp_path):
    csv = "spotify_churn_dataset.csv"
    raw = (ROOT / csv).read_bytes().replace(b"\r\n", b"\n")
    (tmp_path / csv).write_bytes(raw.replace(b"\n", b"\r\n"))
    evidence = "audit_results.json"
    (tmp_path / evidence).write_bytes((ROOT / evidence).read_bytes())
    return tmp_path, tmp_path / csv, tmp_path / evidence


def test_newlines_and_stale_data(files):
    root, csv, _ = files
    assert len(load_report(root)[1]) == 8000
    csv.write_bytes(csv.read_bytes() + b"\n")
    with pytest.raises(EvidenceError, match="stale"):
        load_report(root)


def test_missing_and_malformed(files):
    root, _, audit = files
    audit.unlink()
    with pytest.raises(EvidenceError, match="missing"):
        load_report(root)
    audit.write_text("{")
    with pytest.raises(EvidenceError, match="malformed"):
        load_report(root)


@pytest.mark.parametrize(
    "change",
    [
        lambda a: a.update(schema_version=1),
        lambda a: a["predictions"].update(prior=1),
        lambda a: a["predictions"]["models"]["Random forest"]["groups"]["Plan"][
            "Free"
        ].update(actual=-1),
        lambda a: a["predictions"]["models"]["Logistic regression"]["total"].update(
            expected=0
        ),
        lambda a: a["threshold_sweep"]["tp"].pop(),
        lambda a: a["threshold_sweep"]["fp"].insert(300, 9000),
        lambda a: a["threshold_sweep"]["tp"].reverse(),
        lambda a: a["development_cv"]["in_fold"]["folds"].pop(),
        lambda a: a["development_cv"]["before_cv"]["validation"][1].update(rows=1280),
        lambda a: a["holdout"].update(brier=float("nan")),
        lambda a: a["holdout"].pop("ap_improvement_ci"),
        lambda a: a["holdout"].update(auc_ci=[0.6, 0.4]),
        lambda a: a.update(test_prevalence=0.26),
    ],
)
def test_inconsistent(files, change):
    root, _, path = files
    audit = json.loads(path.read_text())
    change(audit)
    path.write_text(json.dumps(audit))
    with pytest.raises(EvidenceError):
        load_report(root)


def test_feature_counts_match_csv_for_every_plan_and_class():
    from lab.views.explore import feature_bins

    _, frame = load_report(ROOT)
    result = feature_bins(frame)
    assert len(result) == 5
    for feature in result.values():
        assert len(feature["bounds"]) == 17
        for name, counts in feature["counts"].items():
            rows = (
                frame
                if name == "All listeners"
                else frame[frame.subscription_type == name]
            )
            for flag, bins in enumerate(counts):
                assert len(bins) == 16
                assert sum(bins) == (rows.is_churned == flag).sum()


def test_archived_figures_and_source_match_notebook():
    from lab.views.explore import FIGURES, notebook_outputs

    path = ROOT / "spotify_churn_improved.ipynb"
    cells = json.loads(path.read_text(encoding="utf-8"))["cells"]
    figures, models = notebook_outputs(path)
    assert len(figures) == 12 and len(models) == 5
    for index, record in zip(FIGURES, figures, strict=True):
        cell = cells[index]
        assert record["code"] == "".join(cell["source"])
        matches = [
            entry["data"]["image/png"]
            for entry in cell["outputs"]
            if "image/png" in entry.get("data", {})
        ]
        assert record["image"] == "".join("".join(matches[0]).split())
