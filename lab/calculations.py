"""Calculations shared by the offline audit and the read-only report."""

import math
from statistics import NormalDist

import pandas as pd

PROTOCOLS = {
    "no_resampling": ("No resampling", "Valid"),
    "in_fold": ("Inside fold", "Valid"),
    "before_cv": ("Before CV", "Invalid"),
}
GROUPS = {"Plan": "subscription_type", "Market": "country", "Device": "device_type"}


def policy_cost(prevalence, contact_rate, missed_cost, wasted_cost):
    """Expected classification cost per user under random targeting."""
    if not 0 <= prevalence <= 1 or not 0 <= contact_rate <= 1:
        raise ValueError("Prevalence and contact rate must be in [0, 1]")
    if not all(math.isfinite(x) and x >= 0 for x in (missed_cost, wasted_cost)):
        raise ValueError("Costs must be nonnegative")
    return (
        missed_cost * prevalence * (1 - contact_rate)
        + wasted_cost * (1 - prevalence) * contact_rate
    )


def break_even(missed, wasted):
    """Prevalence at which the two endpoint policies have equal cost."""
    if min(missed, wasted) < 0:
        raise ValueError("Costs must be nonnegative")
    return wasted / (missed + wasted) if missed + wasted else None


def policy_summary(prevalence, coverage, missed, wasted):
    choices = {
        "Contact nobody": 0.0,
        "Random contact": coverage,
        "Contact everyone": 1.0,
    }
    costs = {k: policy_cost(prevalence, q, missed, wasted) for k, q in choices.items()}
    best = min(costs.values())
    winners = [
        k
        for k, v in costs.items()
        if math.isclose(v, best, abs_tol=1e-12, rel_tol=1e-12)
    ]
    return costs, winners


def wilson(positives, n):
    """Two-sided 95% Wilson score interval for a binomial proportion."""
    if n <= 0 or not 0 <= positives <= n:
        raise ValueError("Invalid group counts")
    z = NormalDist().inv_cdf(0.975)
    p = positives / n
    denominator = 1 + z**2 / n
    middle = (p + z**2 / (2 * n)) / denominator
    half = z * math.sqrt((p * (1 - p) + z**2 / (4 * n)) / n) / denominator
    return (
        0.0 if positives == 0 else middle - half,
        1.0 if positives == n else middle + half,
    )


def breakdown(data, dimension, digest):
    column = GROUPS[dimension]
    rows = []
    for label, group in data.groupby(column, sort=True):
        n, positive = len(group), int(group.is_churned.sum())
        lo, hi = wilson(positive, n)
        rows.append(
            {
                column: label,
                "churners": positive,
                "total": n,
                "rate": positive / n,
                "lower": lo,
                "upper": hi,
                "note": "Small sample"
                if n < 100 or min(positive, n - positive) < 10
                else "",
                "dataset_sha256": digest,
            }
        )
    return pd.DataFrame(rows)


def fold_results(audit):
    rows = []
    for key, (name, status) in PROTOCOLS.items():
        cv = audit["development_cv"][key]
        for i, (auc, counts) in enumerate(
            zip(cv["folds"], cv["validation"], strict=True), 1
        ):
            rows.append(
                {
                    "protocol": name,
                    "validity": status,
                    "fold": i,
                    "roc_auc": auc,
                    "validation_rows": counts["rows"],
                    "positives": counts["positives"],
                    "seed": audit["seed"],
                    "dataset_sha256": audit["dataset_sha256"],
                }
            )
    return pd.DataFrame(rows)


def comparison(audit):
    """Positive improvement favors the model, including for lower-is-better Brier loss."""
    h = audit["holdout"]
    rows = [
        (
            "ROC-AUC",
            h["roc_auc"],
            0.5,
            h["roc_auc"] - 0.5,
            [x - 0.5 for x in h["auc_ci"]],
        ),
        (
            "Average precision",
            h["average_precision"],
            audit["test_prevalence"],
            h["average_precision"] - audit["test_prevalence"],
            h["ap_improvement_ci"],
        ),
        (
            "Brier loss",
            h["brier"],
            h["prior_brier"],
            h["prior_brier"] - h["brier"],
            h["brier_improvement_ci"],
        ),
    ]
    for name, model, baseline, delta, (lo, hi) in rows:
        direction = (
            "Model worse" if delta < 0 else "Model better" if delta > 0 else "Equal"
        )
        conclusion = (
            "Improvement not established"
            if lo <= 0 <= hi
            else "Improvement established"
            if lo > 0
            else "Worse than baseline"
        )
        yield name, model, baseline, delta, lo, hi, direction, conclusion
