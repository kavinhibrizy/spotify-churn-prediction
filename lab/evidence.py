"""Load saved evidence and compute the exact data shown in the report."""

import hashlib
import io
import json
import math
import statistics

import pandas as pd

from lab.calculations import GROUPS, PROTOCOLS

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

    if audit["schema_version"] != 3:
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
