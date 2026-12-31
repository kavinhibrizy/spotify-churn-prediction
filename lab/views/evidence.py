"""Holdout metrics, descriptive data and historical notebook figures."""

from html import escape

from lab.calculations import GROUPS, breakdown, comparison
from lab.views import download, table


def interval_plot(audit, metric):
    metrics = {entry[0]: entry for entry in comparison(audit)}
    _, model, _, delta, low, high, _, conclusion = metrics[metric]
    if metric == "ROC-AUC":
        lower, upper = audit["holdout"]["auc_ci"]
        point, baseline, reference = model, 0.5, "0.50 · Chance"
        caption = "Held-out ROC-AUC"
    else:
        lower, upper, point = low, high, delta
        baseline, reference = 0.0, "0 · No change"
        caption = f"{metric} improvement"
    radius = max(abs(x - baseline) for x in (lower, upper, point)) * 1.45 or 0.01
    digits = 4 if radius < 0.01 else 3

    def x(v):
        return (v - baseline + radius) / (2 * radius)

    tip = f"{caption} {point} · 95% interval [{lower}, {upper}]"
    return f"""
    <div class="holdout">
      <h3>{caption}</h3>
      <div class="legend">Logistic regression · n = {audit["test_rows"]:,} · {audit["test_positive"]:,} churners</div>
      <div class="estimate"><strong>{point:.4f}</strong> &nbsp; 95% interval [{lower:.{digits}f}, {upper:.{digits}f}]</div>
      <div class="track">
        <div class="reference" style="left:50%"></div>
        <div class="interval" style="left:{x(lower):%};width:{x(upper) - x(lower):%}"></div>
        <div class="point" tabindex="0" aria-label="{tip}" style="left:{x(point):%}"><span class="tip">{tip}</span></div>
      </div>
      <div class="ticks"><span>{baseline - radius:.{digits}f}</span><span>{reference}</span><span>{baseline + radius:.{digits}f}</span></div>
      <div class="legend">Zoomed axis · {conclusion}</div>
    </div>"""


def cohorts(audit, data, group):
    """Precompute descriptive slices independently of the holdout."""
    options = {"All listeners": None}
    for name, col in GROUPS.items():
        if name != group:
            options.update(
                {f"{name} · {v}": (col, v) for v in sorted(data[col].unique())}
            )
    return {
        key: slice_html(audit, data, group, key, mask, index)
        for index, (key, mask) in enumerate(options.items())
    }


def slice_html(audit, data, group, selected, mask, index):
    sample = data
    if mask:
        col, label = mask
        sample = data[data[col] == label]
    if sample.empty:
        return "<p>No matching records.</p>"
    rows = breakdown(sample, group, audit["dataset_sha256"])
    rate = data.is_churned.mean()
    output = f'<p class="legend">Showing {len(sample):,} of {len(data):,} rows · {sample.is_churned.sum():,} churners ({sample.is_churned.mean():.2%}). Holdout estimates stay fixed.</p>'
    limit = min(1, max(0.4, rows.upper.max() * 1.15))
    tracks = []
    for label, n, total, p, low, high, note, _ in rows.itertuples(index=False):
        tracks.append(f"""
        <div class="group-row"><span>{escape(str(label))}</span>
          <div class="track"><div class="reference" style="left:{rate / limit:%}"></div>
            <div class="interval" style="left:{low / limit:%};width:{(high - low) / limit:%}"></div>
            <div class="point" style="left:{p / limit:%}"></div>
          </div><span>{p:.2%}</span></div>""")
    output += f"""
        <div class="legend"><span>Churn rate · 95% Wilson intervals</span>
        <span class="dash-key">Full dataset {data.is_churned.sum():,} / {len(data):,} ({rate:.4%})</span>
        <span>Holdout {audit["test_prevalence"]:.3%}</span></div>
        <div class="groups">{"".join(tracks)}
        <div class="ticks"><span>0%</span><span>{limit / 2:.1%}</span><span>{limit:.1%}</span></div></div>"""
    output += table(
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
    if mask:
        rows["filter"] = selected
    tag = f"_{index}" if mask else ""
    return output + download(
        rows, "Download breakdown (CSV)", f"churn_{group.lower()}{tag}.csv"
    )


def render(audit, data):
    scores = list(comparison(audit))
    summary = table(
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
    return {
        "summary": summary,
        "metrics": {row[0]: interval_plot(audit, row[0]) for row in scores},
        "scores": [
            {
                "name": name,
                "v": f"{v:.4f}",
                "base": f"{baseline:.5f}",
                "d": delta,
                "lo": lo,
                "hi": hi,
                "better": "Lower" if name == "Brier loss" else "Higher",
                "bounds": audit["holdout"]["auc_ci"] if name == "ROC-AUC" else [lo, hi],
            }
            for name, v, baseline, delta, lo, hi, *_ in scores
        ],
        "groups": {group: cohorts(audit, data, group) for group in GROUPS},
    }
