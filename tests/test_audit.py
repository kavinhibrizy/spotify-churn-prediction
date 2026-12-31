import hashlib
import importlib.util
import json
import unittest
from pathlib import Path

import numpy as np

from leakage_audit import interpolate_minority, policy_cost

ROOT = Path(__file__).resolve().parents[1]


class TestAudit(unittest.TestCase):
    def test_interpolation_balances_preserves_and_repeats(self):
        x = np.arange(16, dtype=float).reshape(8, 2)
        y = np.array([0] * 5 + [1] * 3)
        a, b = interpolate_minority(x, y, seed=7)
        c, d = interpolate_minority(x, y, seed=7)
        np.testing.assert_equal(a[:len(x)], x)
        np.testing.assert_equal(b[:len(y)], y)
        np.testing.assert_equal(a, c)
        np.testing.assert_equal(b, d)
        np.testing.assert_equal(np.bincount(b), [5, 5])
        self.assertTrue(np.isfinite(a).all())

    def test_policy_endpoints(self):
        self.assertAlmostEqual(policy_cost(.25, 0, 5, 1), 1.25)
        self.assertAlmostEqual(policy_cost(.25, 1, 5, 1), .75)
        self.assertAlmostEqual(policy_cost(.25, .5, 5, 1), 1.0)

    def test_policy_invalid(self):
        for args in [(1.1, .5, 5, 1), (.2, -.1, 5, 1), (.2, .5, -1, 1)]:
            with self.assertRaises(ValueError):
                policy_cost(*args)

    def test_evidence_matches_data(self):
        result = json.loads((ROOT / "audit_results.json").read_text())
        self.assertEqual(result["dataset_sha256"], hashlib.sha256((ROOT / "spotify_churn_dataset.csv").read_bytes().replace(b"\r\n", b"\n")).hexdigest())
        self.assertEqual(result["development_rows"] + result["test_rows"], result["rows"])
        self.assertAlmostEqual(result["test_positive"] / result["test_rows"], result["test_prevalence"])
        for protocol in result["development_cv"].values():
            self.assertEqual(len(protocol["folds"]), 5)
            self.assertAlmostEqual(np.mean(protocol["folds"]), protocol["mean"])
        h = result["holdout"]
        self.assertLessEqual(h["auc_ci"][0], h["roc_auc"])
        self.assertGreaterEqual(h["auc_ci"][1], h["roc_auc"])


@unittest.skipUnless(importlib.util.find_spec("streamlit"), "Streamlit not installed")
class TestApp(unittest.TestCase):
    def test_app_smoke(self):
        from streamlit.testing.v1 import AppTest
        app = AppTest.from_file(str(ROOT / "app.py")).run(timeout=30)
        self.assertFalse(app.exception)
        self.assertEqual(app.title[0].value, "Churn Reliability Lab")
        self.assertTrue(any("Do not use" in w.value for w in app.warning))
        self.assertEqual(len(app.tabs), 3)
        app.slider[-1].set_value(1.0).run(timeout=30)
        self.assertFalse(app.exception)


if __name__ == "__main__":
    unittest.main()
