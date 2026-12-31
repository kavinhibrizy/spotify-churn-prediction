"""Interactive protocol player and fold-level audit evidence."""

from html import escape

from lab.calculations import PROTOCOLS, fold_results
from lab.views import download, table

TRACKS = {
    "no_resampling": (
        "Original data",
        "Split first. Train on the original class balance and score untouched rows.",
    ),
    "in_fold": (
        "Inside-fold sampling",
        "Create synthetic rows only after splitting. Validation AUC stays near chance.",
    ),
    "before_cv": (
        "Sampling before CV",
        "Sampling first leaks source records across folds and changes the validation mix.",
    ),
}


def chart(cv):
    grid = ""
    for tick in (0, 0.25, 0.5, 0.75, 1):
        style = "chance" if tick == 0.5 else ""
        grid += f'<div class="gridline {style}" style="bottom:{tick:.0%}"><span>{tick:g}</span></div>'

    columns = []
    for key, (name, validity) in PROTOCOLS.items():
        run = cv[key]
        marks = []
        for i, (score, counts) in enumerate(
            zip(run["folds"], run["validation"], strict=True)
        ):
            tip = (
                f"{name} · {validity} · Fold {i + 1}<br>ROC-AUC {score}<br>"
                f"{counts['rows']:,} validation rows · {counts['positives']:,} positives"
            )
            marks.append(
                f'<span tabindex="0" class="fold" style="left:{14 + i * 18}%;bottom:{score:.12%}" '
                f'aria-label="{tip.replace("<br>", ". ")}"><span class="tip">{tip}</span></span>'
            )
        columns.append(f"""
            <div class="protocol {validity.lower()}">
              <div class="marks">
                {"".join(marks)}
                <span class="mean" style="bottom:{run["mean"]:.12%}"><b>{run["mean"]:.3f}</b></span>
              </div>
              <div class="protocol-name">{name} <strong>{validity}</strong></div>
            </div>""")
    return f"""
    <div class="leakage-chart" role="group" aria-label="Validation AUC by protocol">
      <h3>Validation AUC by protocol</h3>
      <div class="legend"><span>ROC-AUC</span><span class="mean-key">Mean</span>
      <span class="dash-key">No ranking skill</span></div>
      <div class="plot">{grid}{"".join(columns)}</div>
    </div>"""


def render(audit):
    cv = audit["development_cv"]
    tracks = [
        {
            **cv[key],
            "name": name,
            "validity": validity,
            "title": TRACKS[key][0],
            "story": TRACKS[key][1],
        }
        for key, (name, validity) in PROTOCOLS.items()
    ]
    details = ""
    rows = fold_results(audit)
    details += table(
        "Validation folds",
        ["Protocol", "Validity", "Fold", "ROC-AUC", "Validation rows", "Positives"],
        [
            (
                r.protocol,
                r.validity,
                r.fold,
                f"{r.roc_auc:.6f}",
                f"{r.validation_rows:,}",
                r.positives,
            )
            for r in rows.itertuples()
        ],
    )
    details += download(rows, "Download fold results (CSV)", "leakage_folds.csv")
    details += table(
        "Protocol summaries",
        ["Protocol", "Validity", "Mean ROC-AUC", "Fold SD"],
        [
            (name, validity, f"{cv[key]['mean']:.4f}", f"{cv[key]['std']:.4f}")
            for key, (name, validity) in PROTOCOLS.items()
        ],
    )
    versions = ", ".join(f"{k} {v}" for k, v in audit["versions"].items())
    details += f'<p class="legend">Fold SD uses all five folds (ddof = 0). Seed {audit["seed"]} · {audit["forest_trees"]} trees · {escape(versions)}</p>'
    details += '<p class="legend">The earlier invalid AUC near 0.82 came from a separate experiment. Reproduce this audit with <code>python leakage_audit.py</code>.</p>'
    return {
        "folds": details,
        "chart": chart(cv),
        "deck": {"tracks": tracks, "digest": audit["dataset_sha256"]},
    }
