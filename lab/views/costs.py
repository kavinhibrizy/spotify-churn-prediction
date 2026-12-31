"""An illustrative, non-causal policy calculator."""

import streamlit as st

from lab.calculations import break_even, policy_summary
from lab.views import table


def reset(defaults):
    st.session_state.update(defaults)


def cost_chart(costs, coverage):
    none, random, everyone = costs.values()
    ceiling = max(none, everyone) * 1.15 or 1

    def y(value):
        return 100 * (1 - value / ceiling)

    st.html(f"""
    <div class="cost-chart">
      <h3>Expected cost per user</h3>
      <div class="legend"><span class="solid-key">Random</span><span class="dash-key">Nobody</span>
      <span class="dot-key">Everyone</span></div>
      <div class="cost-area">
        <div class="gridline" style="bottom:100%"><span>{ceiling:.2f}</span></div>
        <div class="gridline" style="bottom:50%"><span>{ceiling / 2:.2f}</span></div>
        <div class="gridline" style="bottom:0"><span>0</span></div>
        <div class="fixed" style="top:{y(none)}%"></div>
        <div class="fixed all" style="top:{y(everyone)}%"></div>
        <div class="trend" style="--start:{y(none)}%;--end:{y(everyone)}%"></div>
        <span class="point" style="left:{coverage}%;top:{y(random)}%"></span>
      </div>
      <div class="ticks"><span>0%</span><span>50%</span><span>100%</span></div>
      <div class="legend">Random contact coverage · {coverage}% selected</div>
    </div>""")


PRESETS = {
    "Equal costs": (1.0, 1.0),
    "Costly misses": (8.0, 1.0),
    "Costly outreach": (1.0, 8.0),
}


def set_costs():
    chosen = st.session_state.pop("cost_preset", None)
    if chosen in PRESETS:
        st.session_state.missed, st.session_state.wasted = PRESETS[chosen]


def render(audit):
    st.html("<h2>Compare hypothetical contact policies</h2>")
    st.pills(
        "Try an error-cost scenario",
        list(PRESETS),
        key="cost_preset",
        on_change=set_costs,
    )
    controls, results = st.columns([4, 8], gap="medium")
    defaults = {
        "prevalence": audit["test_prevalence"],
        "coverage": 20,
        "missed": 5.0,
        "wasted": 1.0,
    }
    with controls:
        live = st.empty()
        p = st.number_input(
            "Churn prevalence",
            0.0,
            1.0,
            defaults["prevalence"],
            0.005,
            format="%.5f",
            key="prevalence",
            persist_state="session",
        )
        coverage = st.slider(
            "Contact coverage",
            0,
            100,
            defaults["coverage"],
            5,
            format="%d%%",
            key="coverage",
            persist_state="session",
        )
        missed = st.slider(
            "Cost per missed churner",
            0.0,
            10.0,
            defaults["missed"],
            0.5,
            key="missed",
            persist_state="session",
        )
        wasted = st.slider(
            "Cost per unnecessary contact",
            0.0,
            10.0,
            defaults["wasted"],
            0.5,
            key="wasted",
            persist_state="session",
        )
        st.button("Reset assumptions", on_click=reset, args=(defaults,))
    with results:
        st.write(
            "Assumes correct contacts cost nothing and contact does not change churn. This is not campaign advice."
        )
        costs, winners = policy_summary(p, coverage / 100, missed, wasted)
        live.html(
            f'<div class="live-cost"><span>Random contact · {coverage}%</span><strong>{costs["Random contact"]:.3f} / user</strong></div>'
        )
        table(
            "Expected costs",
            ["Policy", "Cost units per user"],
            [(name, f"{amount:.3f}") for name, amount in costs.items()],
        )
        label = "Lowest cost" if len(winners) == 1 else "Tied for lowest cost"
        st.markdown(f"**{label}** · {' / '.join(winners)}")
        threshold = break_even(missed, wasted)
        statement = (
            "All policies cost zero at every prevalence."
            if threshold is None
            else f"All policies break even at {threshold:.2%} churn prevalence."
        )
        st.caption(f"Abstract units per user in a hypothetical population. {statement}")
        cost_chart(costs, coverage)
