from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def app():
    return AppTest.from_file(str(ROOT / "app.py"), default_timeout=20).run()


def content(app):
    assert not app.exception and not app.error and not app.warning
    return " ".join(h.value for h in app.get("html"))


def test_navigation_and_details(app):
    assert "Do not use this model to target individuals." in content(app)
    assert app.segmented_control[0].value == "Explore"
    app.segmented_control[0].set_value("Leakage").run()
    assert app.segmented_control[0].value == "Leakage"
    assert not app.toggle[0].value and not app.get("download_button")
    app.toggle[0].set_value(True).run()
    assert "Fold SD" in content(app) and "Invalid" in content(app)
    app.segmented_control[0].set_value("Evidence").run()
    assert "Improvement not established" in content(app)
    app.selectbox[0].set_value("Device").run()
    assert "Mobile" in content(app) and "0.4965" in content(app)
    app.segmented_control[0].set_value("Leakage").run()
    assert app.toggle[0].value
    app.segmented_control[0].set_value("Evidence").run()
    assert app.selectbox[0].value == "Device"


def test_costs_persist_and_reset(app):
    app.segmented_control[0].set_value("Costs").run()
    assert app.number_input[0].value == 0.25875
    assert all(value in content(app) for value in ("1.294", "1.183", "0.741"))
    app.number_input[0].set_value(0.4)
    app.slider[0].set_value(65)
    app.slider[1].set_value(0.0)
    app.slider[2].set_value(0.0).run()
    assert any("Tied for lowest cost" in item.value for item in app.markdown)
    app.segmented_control[0].set_value("Leakage").run()
    app.segmented_control[0].set_value("Costs").run()
    assert [s.value for s in app.slider] == [65, 0, 0]
    assert app.number_input[0].value == 0.4
    app.button[0].click().run()
    assert [s.value for s in app.slider] == [20, 5, 1]
    assert app.number_input[0].value == 0.25875
    assert "1.183" in content(app)
