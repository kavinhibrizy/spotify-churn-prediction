"""Holdout metrics, descriptive data and historical notebook figures."""

from html import escape

import streamlit as st

from lab.calculations import GROUPS, breakdown, comparison
from lab.views import download, table


def interval_plot(audit):
    h = audit["holdout"]
    lower, upper = h["auc_ci"]
    point = h["roc_auc"]
    radius = max(abs(x - 0.5) for x in (lower, upper, point)) * 1.45
    radius = min(0.5, max(0.05, radius))

    def x(v):
        return (v - 0.5 + radius) / (2 * radius)

    tip = f"ROC-AUC {point} · 95% interval [{lower}, {upper}]"
    st.html(f"""
    <div class="holdout">
      <h3>Held-out ROC-AUC</h3>
      <div class="legend">Logistic regression · n = {audit["test_rows"]:,} · {audit["test_positive"]:,} churners</div>
      <div class="estimate"><strong>{point:.4f}</strong> &nbsp; 95% interval [{lower:.3f}, {upper:.3f}]</div>
      <div class="track">
        <div class="reference" style="left:50%"></div>
        <div class="interval" style="left:{x(lower):%};width:{x(upper) - x(lower):%}"></div>
        <div class="point" tabindex="0" aria-label="{tip}" style="left:{x(point):%}"><span class="tip">{tip}</span></div>
      </div>
      <div class="ticks"><span>{0.5 - radius:.2f}</span><span>0.50 · Chance</span><span>{0.5 + radius:.2f}</span></div>
      <div class="legend">Zoomed axis · ROC-AUC</div>
    </div>""")


def cohorts(audit, data):
    st.html("<h2>Observed churn in the full dataset</h2>")
    group = st.selectbox(
        "Break down by", list(GROUPS), key="group", persist_state="session"
    )
    rows = breakdown(data, group, audit["dataset_sha256"])
    rate = data.is_churned.mean()
    st.caption(
        f"Descriptive data from all {len(data):,} rows. This selection does not filter or recompute the holdout results. Group differences are not causal."
    )
    limit = min(1, max(0.4, rows.upper.max() * 1.15))
    tracks = []
    for label, n, total, p, low, high, note, _ in rows.itertuples(index=False):
        tracks.append(f"""
        <div class="group-row"><span>{escape(str(label))}</span>
          <div class="track"><div class="reference" style="left:{rate / limit:%}"></div>
            <div class="interval" style="left:{low / limit:%};width:{(high - low) / limit:%}"></div>
            <div class="point" style="left:{p / limit:%}"></div>
          </div><span>{p:.2%}</span></div>""")
    st.html(f"""
        <div class="legend"><span>Churn rate · 95% Wilson intervals</span>
        <span class="dash-key">Full dataset {data.is_churned.sum():,} / {len(data):,} ({rate:.4%})</span>
        <span>Holdout {audit["test_prevalence"]:.3%}</span></div>
        <div class="groups">{"".join(tracks)}
        <div class="ticks"><span>0%</span><span>{limit / 2:.1%}</span><span>{limit:.1%}</span></div></div>""")
    table(
        "Observed churn",
        [group, "Churners", "Total", "Rate", "Lower", "Upper"],
        [
            (
                f"{label} · {note}" if note else label,
                n,
                f"{total:,}",
                f"{p:.2%}",
                f"{lo:.2%}",
                f"{hi:.2%}",
            )
            for label, n, total, p, lo, hi, note, _ in rows.itertuples(index=False)
        ],
    )
    download(rows, "Download breakdown (CSV)", f"churn_{group.lower()}.csv")


def render(audit, data, assets):
    st.html("<h2>Does the model beat a simple baseline?</h2>")
    plot, caveat = st.columns([8, 4], gap="medium")
    with plot:
        interval_plot(audit)
    with caveat:
        st.html("""<div class="order"><h3>What the interval covers</h3>
        Earlier work used this holdout. The 1,000 bootstrap draws resample test rows for one fitted model.
        Uncertainty from retraining or future data is outside this interval.</div>""")
    table(
        "Holdout comparison",
        [
            "Metric",
            "Model",
            "Baseline",
            "Improvement",
            "95% interval for improvement",
            "Direction",
        ],
        [
            (
                name,
                f"{model:.4f}",
                f"{base:.5f}" if name == "Average precision" else f"{base:.4f}",
                f"{delta:+.4f}",
                f"[{lo:+.4f}, {hi:+.4f}]",
                f"{direction} · {conclusion}",
            )
            for name, model, base, delta, lo, hi, direction, conclusion in comparison(
                audit
            )
        ],
    )
    st.caption(
        "Positive improvement favors the model. Higher ROC-AUC and average precision are better. Lower Brier loss is better. Baselines use chance, holdout prevalence and the training prior, respectively."
    )
    cohorts(audit, data)
    with st.expander("Archived notebook evidence"):
        st.write(
            "Archived notebook · Holdout AUC 0.496, 95% interval [0.464, 0.527]. The 100 label permutations gave p = 0.188. This test did not reject the null hypothesis. Zero signal remains unproven."
        )
        for file, caption, alt in [
            (
                "null-test.png",
                "Label-shuffle null distribution",
                "Frequency of shuffled-label cross-validation AUC values compared with the observed score.",
            ),
            (
                "roc-pr-curves.png",
                "Held-out ROC and precision–recall",
                "ROC and precision–recall curves near the chance and prevalence baselines.",
            ),
        ]:
            if (assets / file).is_file():
                st.image(str(assets / file), caption=caption, alt=alt, width="stretch")
            else:
                st.caption(f"{caption} · Archived figure unavailable.")
