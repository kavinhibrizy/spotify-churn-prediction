"""Interactive protocol player and fold-level audit evidence."""

from pathlib import Path

import streamlit as st

from lab.calculations import PROTOCOLS, fold_results
from lab.views import download, table

ASSETS = Path(__file__).resolve().parents[2] / "assets"
player = st.components.v2.component(
    "protocol_player",
    html=(ASSETS / "deck.html").read_text(encoding="utf-8"),
    css=(ASSETS / "deck.css").read_text(encoding="utf-8"),
    js=(ASSETS / "deck.js").read_text(encoding="utf-8"),
)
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
    st.html(f"""
    <div class="leakage-chart" role="group" aria-label="Validation AUC by protocol">
      <h3>Validation AUC by protocol</h3>
      <div class="legend"><span>ROC-AUC</span><span class="mean-key">Mean</span>
      <span class="dash-key">No ranking skill</span></div>
      <div class="plot">{grid}{"".join(columns)}</div>
    </div>""")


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
    player(data={"tracks": tracks, "digest": audit["dataset_sha256"]}, key="player")
    st.html(
        f'<div class="verdict"><strong>Do not use this model to target individuals.</strong> '
        f"The invalid AUC of {cv['before_cv']['mean']:.3f} comes from splitting after synthetic sampling.</div>"
    )
    plot, order = st.columns([8, 4], gap="medium")
    with plot:
        chart(cv)
        st.caption(
            f"Random forest · {audit['development_rows']:,} development rows. Each marker shows one fold. Hover or focus for exact counts."
        )
    with order:
        st.html("""
        <div class="order">
          <h3>Split order</h3>
          <strong class="valid">Valid · Inside fold</strong>
          <ol><li>Split into folds.</li><li>Fit preprocessing on training rows.</li>
          <li>Interpolate training rows only.</li><li>Score original validation rows.</li></ol>
          <strong class="invalid">Invalid · Before CV</strong>
          <ol><li>Fit preprocessing on all development rows.</li><li>Interpolate across that entire set.</li>
          <li>Split into folds.</li><li>Score balanced folds with synthetic rows.</li></ol>
        </div>""")
    st.html(
        '<div class="note">The invalid protocol also changes the validation population. Its folds cannot be paired with the valid folds.</div>'
    )
    if st.toggle("Show fold details", key="details", persist_state="session"):
        rows = fold_results(audit)
        table(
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
        download(rows, "Download fold results (CSV)", "leakage_folds.csv")
        table(
            "Protocol summaries",
            ["Protocol", "Validity", "Mean ROC-AUC", "Fold SD"],
            [
                (name, validity, f"{cv[key]['mean']:.4f}", f"{cv[key]['std']:.4f}")
                for key, (name, validity) in PROTOCOLS.items()
            ],
        )
        st.caption(
            f"Fold SD measures spread across all five folds (ddof = 0). Seed {audit['seed']} · {audit['forest_trees']} trees. "
            "The archived notebook cites a historical invalid AUC near 0.82. This audit is a separate experiment."
        )
        st.json(audit["versions"])
        st.code("python leakage_audit.py", language="bash")
