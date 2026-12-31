"""Load saved evidence and compute the exact data shown in the report."""

import hashlib
import io
import json
import math
import statistics

import pandas as pd

from lab.calculations import GROUPS, PROTOCOLS, wilson

MEASURES = (
    "listening_time",
    "skip_rate",
    "age",
    "songs_played_per_day",
    "ads_listened_per_week",
)


class EvidenceError(ValueError):
    """An actionable reason to suppress the report."""


def validate(audit, data):
    def fraction(x):
        return type(x) in (int, float) and 0 <= x <= 1

    if audit["schema_version"] != 4:
        raise EvidenceError("Unsupported audit schema.")
    for key in (
        "development_positive",
        "rows",
        "test_rows",
        "development_rows",
        "test_positive",
        "seed",
        "forest_trees",
    ):
        if type(audit[key]) is not int or audit[key] < 0:
            raise ValueError(key)
    if not (
        len(data) == audit["rows"] == audit["development_rows"] + audit["test_rows"]
        and 0 < audit["test_positive"] < audit["test_rows"] < len(data)
        and math.isclose(
            audit["test_positive"] / audit["test_rows"], audit["test_prevalence"]
        )
        and audit["forest_trees"] > 0
        and isinstance(audit["versions"], dict)
        and all(
            isinstance(audit["versions"][k], str) and audit["versions"][k].strip()
            for k in ("numpy", "pandas", "scikit_learn")
        )
        and 0 < audit["development_positive"] < audit["development_rows"]
        and data.is_churned.sum()
        == audit["test_positive"] + audit["development_positive"]
        and set(data["is_churned"]) == {0, 1}
        and not data.isna().any().any()
        and all(data[col].map(math.isfinite).all() for col in MEASURES)
    ):
        raise ValueError("Sample metadata")
    for key, n in (
        ("tp", audit["test_positive"]),
        ("fp", audit["test_rows"] - audit["test_positive"]),
    ):
        values = audit["threshold_sweep"][key]
        if not (
            isinstance(values, list)
            and len(values) == 1001
            and values[0] == n
            and all(type(x) is int and 0 <= x <= n for x in values)
            and values == sorted(values, reverse=True)
        ):
            raise ValueError("Threshold sweep")
    for key in PROTOCOLS:
        result = audit["development_cv"][key]
        scores = result["folds"]
        counts = result["validation"]
        n, pos = audit["development_rows"], audit["development_positive"]
        if key == "before_cv":
            pos = max(n - pos, pos)
            n = 2 * pos
        if not (
            isinstance(counts, list)
            and len(counts) == 5
            and all(type(c[k]) is int for c in counts for k in ("rows", "positives"))
            and all(
                0 < c["positives"] < c["rows"]
                and abs(c["rows"] - n / 5) < 1
                and abs(c["positives"] - pos / 5) < 1
                for c in counts
            )
            and sum(c["rows"] for c in counts) == n
            and sum(c["positives"] for c in counts) == pos
        ):
            raise ValueError("Fold composition")
        if not (
            isinstance(scores, list)
            and len(scores) == 5
            and all(map(fraction, scores))
            and math.isclose(statistics.mean(scores), result["mean"], abs_tol=1e-12)
            and math.isclose(statistics.pstdev(scores), result["std"], abs_tol=1e-12)
        ):
            raise ValueError(key)
    h = audit["holdout"]
    for key in ("ap_improvement_ci", "brier_improvement_ci"):
        lo, hi = h[key]
        if not (-1 <= lo <= hi <= 1):
            raise ValueError(key)
    low, high = h["auc_ci"]
    if not all(
        fraction(h[k]) for k in ("roc_auc", "average_precision", "brier", "prior_brier")
    ) or not (fraction(low) and fraction(high) and low <= high):
        raise ValueError("Holdout metrics")

    validate_predictions(audit)


def validate_predictions(audit):
    """Require complete, internally consistent aggregates before drawing scenarios."""
    pred = audit["predictions"]
    prior = audit["development_positive"] / audit["development_rows"]
    if not math.isclose(pred["prior"], prior):
        raise ValueError("Training prior")
    models = pred["models"]
    if set(models) != {"Logistic regression", "Random forest"}:
        raise ValueError("Prediction methods")
    observed = {}

    def check(group):
        n, y = group["n"], group["actual"]
        if type(n) is not int or type(y) is not int or not 0 <= y <= n or n == 0:
            raise ValueError("Prediction counts")
        if not 0 <= group["expected"] <= n:
            raise ValueError("Prediction total")
        lo, hi = group["interval"]
        expected_lo, expected_hi = wilson(y, n)
        if not (math.isclose(lo, expected_lo) and math.isclose(hi, expected_hi)):
            raise ValueError("Observed interval")

    for name, model in models.items():
        if not all(0 <= model[k] <= 1 for k in ("auc", "brier")):
            raise ValueError("Model metrics")
        if name == "Logistic regression" and not (
            math.isclose(model["auc"], audit["holdout"]["roc_auc"])
            and math.isclose(model["brier"], audit["holdout"]["brier"])
        ):
            raise ValueError("Holdout agreement")
        total = model["total"]
        check(total)
        if (total["n"], total["actual"]) != (
            audit["test_rows"],
            audit["test_positive"],
        ):
            raise ValueError("Prediction population")
        groups = model["groups"]
        if set(groups) != {*GROUPS, "Free · ads/week", "Score bands"}:
            raise ValueError("Prediction dimensions")
        for dimension, breakdown in groups.items():
            target = groups["Plan"]["Free"] if dimension == "Free · ads/week" else total
            if not isinstance(breakdown, dict) or not breakdown:
                raise ValueError("Missing groups")
            for label, row in breakdown.items():
                check(row)
                if dimension != "Score bands":
                    key = dimension, label
                    counts = row["n"], row["actual"]
                    if observed.setdefault(key, counts) != counts:
                        raise ValueError("Group composition")
            for field in ("n", "actual", "expected"):
                if not math.isclose(
                    sum(r[field] for r in breakdown.values()),
                    target[field],
                    abs_tol=1e-10,
                ):
                    raise ValueError("Inconsistent prediction aggregates")


def load_report(root):
    try:
        raw = (root / "spotify_churn_dataset.csv").read_bytes().replace(b"\r\n", b"\n")
        audit = json.loads((root / "audit_results.json").read_text(encoding="utf-8"))
        if hashlib.sha256(raw).hexdigest() != audit["dataset_sha256"]:
            raise EvidenceError("The saved audit is stale for this CSV.")
        data = pd.read_csv(
            io.BytesIO(raw), usecols=[*GROUPS.values(), *MEASURES, "is_churned"]
        )
        validate(audit, data)
        return audit, data
    except EvidenceError:
        raise
    except OSError as exc:
        raise EvidenceError("The CSV or audit file is missing or unreadable.") from exc
    except (ValueError, KeyError, TypeError, OverflowError) as exc:
        raise EvidenceError(
            "The CSV or audit file is malformed or inconsistent."
        ) from exc
