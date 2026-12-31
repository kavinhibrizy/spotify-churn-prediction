"""Read notebook outputs without running a kernel. Send only aggregate data to the lab."""

import base64
import json
import re
from pathlib import Path

import numpy as np
import streamlit as st

ASSETS = Path(__file__).resolve().parents[2] / "assets"
explorer = st.components.v2.component(
    "science_explorer",
    html=(ASSETS / "explore.html").read_text(encoding="utf-8"),
    css=(ASSETS / "explore.css").read_text(encoding="utf-8"),
    js=(ASSETS / "explore.js").read_text(encoding="utf-8"),
)
FIGURES = {
    37: (
        "Learning curve",
        "The random forest fits training rows closely. Its validation curve stays near chance as more data arrives.",
    ),
    42: (
        "Five-model comparison",
        "Fold variation overlaps the chance line. A small lead in mean AUC is weak evidence for ranking new users.",
    ),
    61: (
        "ROC and precision–recall",
        "The ROC curve follows the diagonal. Precision stays near the churn rate over much of the recall range.",
    ),
    60: (
        "Confusion matrix",
        "The archived cost threshold flags everyone, recovering all churners while also flagging all retained listeners.",
    ),
    56: (
        "Calibration",
        "The predictions cluster near the base rate. Compare each observed fraction with the diagonal.",
    ),
    64: (
        "Permutation importance",
        "The measured changes in holdout AUC are small. This ranking cannot identify causal drivers.",
    ),
    36: (
        "Label-shuffle test",
        "The observed score sits within the shuffled-label distribution. The 100 permutations give p = 0.188.",
    ),
    24: (
        "Feature correlation",
        "Read the target row to check linear relationships with churn. Correlation can miss nonlinear effects.",
    ),
    18: (
        "Distributions by churn",
        "Compare the overlap between retained and churned listeners for each numeric feature.",
    ),
    19: (
        "Numeric box plots",
        "Compare medians and spread within each feature rather than comparing units across plots.",
    ),
    21: (
        "Churn by category",
        "The horizontal reference shows the full-sample rate. Differences between groups are descriptive.",
    ),
    15: (
        "Churn balance",
        "A classifier that predicts retention for everyone can look accurate even while missing every churner.",
    ),
}
FEATURES = {
    "listening_time": "Listening time",
    "skip_rate": "Skip rate",
    "age": "Age",
    "songs_played_per_day": "Songs per day",
    "ads_listened_per_week": "Ads per week",
}


def notebook_outputs(path):
    cells = json.loads(path.read_text(encoding="utf-8"))["cells"]
    figures = []
    for index, (title, note) in FIGURES.items():
        cell = cells[index]
        image = next(
            out["data"]["image/png"]
            for out in cell["outputs"]
            if "image/png" in out.get("data", {})
        )
        encoded = "".join("".join(image).split())
        if not base64.b64decode(encoded, validate=True).startswith(
            b"\x89PNG\r\n\x1a\n"
        ):
            raise ValueError("Expected an archived PNG")
        figures.append(
            {
                "title": title,
                "note": note,
                "image": encoded,
                "code": "".join(cell["source"]),
            }
        )
    # Use the printed table values at their original three-decimal precision.
    html = "".join(cells[41]["outputs"][0]["data"]["text/html"])
    columns = re.findall(r"<th>([a-z0-9_]+)</th>", html.split("</thead>")[0])
    models = []
    for block in html.split("<tbody>")[1].split("</tr>"):
        fields = re.findall(r"<td>([^<]+)</td>", block)
        if fields:
            models.append(
                dict(zip(columns, [fields[0], *map(float, fields[1:])], strict=True))
            )
    expected = {
        "model",
        "roc_auc_mean",
        "roc_auc_std",
        "train_roc_auc",
        "pr_auc_mean",
        "precision_mean",
        "recall_mean",
        "f1_mean",
    }
    if len(models) != 5 or any(not expected.issubset(row) for row in models):
        raise ValueError("Unexpected notebook comparison table")
    return figures, models


def feature_bins(data):
    """Use the same edges across plans, retaining both class counts."""
    results = {}
    plans = {"All listeners": data, **dict(tuple(data.groupby("subscription_type")))}
    for col, title in FEATURES.items():
        bounds = np.histogram_bin_edges(data[col], bins=16)
        counts = {}
        for plan, rows in plans.items():
            counts[plan] = [
                np.histogram(rows.loc[rows.is_churned == flag, col], bins=bounds)[
                    0
                ].tolist()
                for flag in (0, 1)
            ]
        results[title] = {"bounds": bounds.tolist(), "counts": counts}
    return results


def payload(audit, data, root):
    figures, models = notebook_outputs(root / "spotify_churn_improved.ipynb")
    return {
        "sweep": audit["threshold_sweep"],
        "auc": audit["holdout"]["roc_auc"],
        "ap": audit["holdout"]["average_precision"],
        "features": feature_bins(data),
        "models": models,
        "figures": figures,
    }


def render(audit, data, root):
    try:
        pack = payload(audit, data, root)
    except (OSError, ValueError, TypeError, IndexError, KeyError, StopIteration):
        st.error(
            "Unable to read the saved figures or model table. Restore the archived notebook and verify the CSV."
        )
        return
    explorer(data=pack, key="science")
    st.html(
        '<div class="verdict"><strong>Do not use this model to target individuals.</strong> The holdout was used in earlier work. Threshold exploration on these same rows is descriptive.</div>'
    )
