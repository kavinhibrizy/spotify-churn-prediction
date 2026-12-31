"""Inputs to the client-side classification cost chart."""

PRESETS = {
    "Equal costs": (1.0, 1.0),
    "Costly misses": (8.0, 1.0),
    "Costly outreach": (1.0, 8.0),
}


def settings(audit):
    return {"prevalence": audit["test_prevalence"], "presets": PRESETS}
