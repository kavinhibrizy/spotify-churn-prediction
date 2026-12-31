"""Offline prediction summaries. Never persist an individual's score."""

import numpy as np
import pandas as pd
from sklearn.metrics import brier_score_loss, roc_auc_score

from lab.calculations import GROUPS, wilson


def prediction_report(features, actual, probabilities, prior):
    """Compare two frozen models on the same reused holdout.

    The observed column is used only after scoring. Boundaries for the score
    bands keep ties together. Weekly exposure slices include only Free users.
    """
    frame = features.reset_index(drop=True)
    free = frame["subscription_type"].eq("Free")
    ads = pd.cut(
        frame["ads_listened_per_week"].where(free),
        [-np.inf, 9, 19, 29, 39, np.inf],
        labels=["0–9", "10–19", "20–29", "30–39", "40+"],
    )
    report = {"prior": float(prior), "models": {}}
    for model, prob in probabilities.items():

        def summarize(indices, prob=prob):
            count = len(indices)
            positives = int(actual[indices].sum())
            lower, upper = wilson(positives, count)
            return {
                "n": count,
                "actual": positives,
                "expected": float(prob[indices].sum()),
                "interval": [lower, upper],
            }

        bands = pd.qcut(pd.Series(prob), q=5, labels=False, duplicates="drop")
        dimensions = {
            **{name: frame[col] for name, col in GROUPS.items()},
            "Free · ads/week": ads,
            "Score bands": bands.map(lambda v: f"Band {int(v) + 1}"),
        }
        grouped = {}
        for name, key in dimensions.items():
            slices = frame.groupby(key, observed=True, sort=True).indices
            grouped[name] = {
                str(label): summarize(idx) for label, idx in slices.items()
            }
        report["models"][model] = {
            "auc": float(roc_auc_score(actual, prob)),
            "brier": float(brier_score_loss(actual, prob)),
            "total": summarize(np.arange(len(actual))),
            "groups": grouped,
        }
    return report
