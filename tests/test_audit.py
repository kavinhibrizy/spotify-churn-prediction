import hashlib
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
        np.testing.assert_equal(a[: len(x)], x)
        np.testing.assert_equal(b[: len(y)], y)
        np.testing.assert_equal(a, c)
        np.testing.assert_equal(b, d)
        np.testing.assert_equal(np.bincount(b), [5, 5])
        self.assertTrue(np.isfinite(a).all())

    def test_policy_endpoints(self):
        self.assertAlmostEqual(policy_cost(0.25, 0, 5, 1), 1.25)
        self.assertAlmostEqual(policy_cost(0.25, 1, 5, 1), 0.75)
        self.assertAlmostEqual(policy_cost(0.25, 0.5, 5, 1), 1.0)

    def test_policy_invalid(self):
        for args in [(1.1, 0.5, 5, 1), (0.2, -0.1, 5, 1), (0.2, 0.5, -1, 1)]:
            with self.assertRaises(ValueError):
                policy_cost(*args)

    def test_evidence_matches_data(self):
        result = json.loads((ROOT / "audit_results.json").read_text())
        self.assertEqual(
            result["dataset_sha256"],
            hashlib.sha256(
                (ROOT / "spotify_churn_dataset.csv")
                .read_bytes()
                .replace(b"\r\n", b"\n")
            ).hexdigest(),
        )
        self.assertEqual(
            result["development_rows"] + result["test_rows"], result["rows"]
        )
        self.assertAlmostEqual(
            result["test_positive"] / result["test_rows"], result["test_prevalence"]
        )
        for protocol in result["development_cv"].values():
            self.assertEqual(len(protocol["folds"]), 5)
            self.assertAlmostEqual(np.mean(protocol["folds"]), protocol["mean"])
        h = result["holdout"]
        self.assertLessEqual(h["auc_ci"][0], h["roc_auc"])
        self.assertGreaterEqual(h["auc_ci"][1], h["roc_auc"])

    def test_composition_and_previous_estimates(self):
        a = json.loads((ROOT / "audit_results.json").read_text())
        self.assertEqual((a["development_positive"], a["test_positive"]), (1657, 414))
        for name, run in a["development_cv"].items():
            counts = run["validation"]
            sizes = sorted(c["rows"] for c in counts)
            if name == "before_cv":
                self.assertEqual(sizes, [1897] * 4 + [1898])
                self.assertEqual(sum(c["positives"] for c in counts), 4743)
            else:
                self.assertEqual(sizes, [1280] * 5)
                self.assertEqual(sum(c["positives"] for c in counts), 1657)
            self.assertAlmostEqual(np.std(run["folds"]), run["std"], places=12)
        h = a["holdout"]
        np.testing.assert_allclose(
            [h["roc_auc"], h["average_precision"], h["brier"], *h["auc_ci"]],
            [
                0.49649493690479096,
                0.25351687412002005,
                0.19266991484972742,
                0.46717646532760715,
                0.5299159358403088,
            ],
            atol=1e-12,
            rtol=0,
        )

    def test_sweep_includes_ties_and_endpoints(self):
        from leakage_audit import threshold_sweep

        actual = np.array([1, 0, 0, 1, 0])
        scores = np.array([0, 0.5, 0.5, 0.5, 1])
        sweep = threshold_sweep(actual, scores)
        for i in range(1001):
            flagged = scores >= i / 1000
            for label, key in enumerate(("fp", "tp")):
                self.assertEqual(sweep[key][i], np.sum(flagged & (actual == label)))

    def test_offline_audit_reproduces_snapshot(self):
        from leakage_audit import audit

        expected = json.loads((ROOT / "audit_results.json").read_text())
        actual = audit()
        for key in (
            "dataset_sha256",
            "schema_version",
            "threshold_sweep",
            "development_positive",
            "test_positive",
        ):
            self.assertEqual(actual[key], expected[key])
        for name, model in expected["predictions"]["models"].items():
            generated = actual["predictions"]["models"][name]
            for metric in ("auc", "brier"):
                self.assertAlmostEqual(model[metric], generated[metric], places=12)
            for dim, groups in model["groups"].items():
                for group, row in groups.items():
                    new = generated["groups"][dim][group]
                    self.assertEqual(row["n"], new["n"])
                    self.assertEqual(row["actual"], new["actual"])
                    self.assertAlmostEqual(row["expected"], new["expected"], places=9)
        for key, run in expected["development_cv"].items():
            new = actual["development_cv"][key]
            self.assertEqual(new["validation"], run["validation"])
            for field in ("folds", "mean", "std"):
                np.testing.assert_allclose(new[field], run[field], atol=1e-12, rtol=0)
        for key, value in expected["holdout"].items():
            np.testing.assert_allclose(
                actual["holdout"][key], value, atol=1e-12, rtol=0
            )
