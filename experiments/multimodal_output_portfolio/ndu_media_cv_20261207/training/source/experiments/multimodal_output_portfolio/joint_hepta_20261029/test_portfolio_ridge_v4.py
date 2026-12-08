"""Output-count, source isolation and explicit Q5-to-V4 numeric transfer."""

import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from .portfolio_ridge_v4 import (
    PortfolioRidgeV4, fit_portfolio_ridge, import_q5_head, load_portfolio_head,
    portfolio_source_cross_validation, save_portfolio_head,
)
from .sampled_branch_predictor_v3 import fit_public_ridge, save_head


class PortfolioRidgeTests(unittest.TestCase):
    def test_five_and_fortyone_outputs_satisfy_full_penalized_normal_equations(self):
        rng = np.random.default_rng(9700600)
        for outputs in (5, 41):
            for n, width in ((12, 3), (8, 25)):
                x = rng.normal(size=(n, width)); x[:, -1] = .1
                target = rng.uniform(.05, .8, size=(n, outputs))
                head = fit_portfolio_ridge(x, target)
                standardized = (x - head.mean) / head.scale
                residual = head.predict(x) - target
                gradient = standardized.T @ residual / n + .001 * head.weights
                self.assertLess(float(np.abs(gradient).max()), 2e-11)
                self.assertLess(float(np.abs(residual.mean(0)).max()), 2e-11)
                self.assertEqual(head.scale[-1], 1.)
                self.assertEqual(head.outputs, outputs)
                self.assertEqual(head.feature_width, width)

    def test_all_rows_of_held_sources_are_excluded_from_fit_and_normalization(self):
        rng = np.random.default_rng(9700601)
        ids = np.repeat(np.arange(12), 2); x = rng.normal(size=(24, 7)); target = rng.uniform(.1, .7, size=(24, 41))
        first = portfolio_source_cross_validation(x, target, ids)
        changed_target = target.copy(); changed_target[ids % 4 == 0] += 5.
        second = portfolio_source_cross_validation(x, changed_target, ids)
        np.testing.assert_array_equal(first["predictions"][ids % 4 == 0], second["predictions"][ids % 4 == 0])
        changed_x = x.copy(); changed_x[ids % 4 == 0] += 1e4
        third = portfolio_source_cross_validation(changed_x, target, ids)
        self.assertEqual(first["fold_receipts"][0], third["fold_receipts"][0])
        for receipt in first["fold_receipts"]:
            self.assertFalse(set(receipt["fit_sources"]) & set(receipt["held_sources"]))

    def test_parent_Q5_import_preserves_predictions_bitwise_without_restoring_old_profile(self):
        rng = np.random.default_rng(9700602); x = rng.normal(size=(8, 11)); y = rng.uniform(.1, .5, size=(8, 5))
        original = fit_public_ridge(x, y)
        with tempfile.TemporaryDirectory() as directory:
            receipt = save_head(Path(directory) / "parent", original)
            imported = import_q5_head(Path(directory) / "parent", receipt, parent_train_freeze_sha256="b" * 64)
            np.testing.assert_array_equal(imported.predict(x), original.predict(x))
            self.assertEqual(imported.receipt()["parameter_sha256"], receipt["parameter_sha256"])
            self.assertFalse(imported.receipt()["origin"]["old_execution_profile_restored"])
            self.assertFalse(np.shares_memory(imported.weights, original.weights))
            with self.assertRaises(ValueError):
                import_q5_head(Path(directory) / "parent", receipt, parent_train_freeze_sha256="missing")

    def test_restore_rejects_changed_implementation_and_semantic_arrays_after_file_reseal(self):
        rng = np.random.default_rng(9700603)
        head = fit_portfolio_ridge(rng.normal(size=(8, 6)), rng.uniform(.1, .6, size=(8, 41)))
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary) / "head"; receipt = save_portfolio_head(directory, head)
            restored = load_portfolio_head(directory, receipt)
            self.assertEqual(restored.receipt(), head.receipt())
            with patch(__package__ + ".portfolio_ridge_v4._source_sha", return_value="c" * 64):
                with self.assertRaises(ValueError):
                    load_portfolio_head(directory, receipt)
            arrays = {name: np.array(getattr(head, name), copy=True) for name in ("mean", "scale", "weights", "intercept")}
            arrays["weights"][0, 0] += .25
            path = directory / "PARAMETERS.npz"; np.savez(path, **arrays)
            forged_file_receipt = {**receipt, "parameters_file_sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
            (directory / "HEAD.json").write_text(json.dumps(forged_file_receipt))
            with self.assertRaises(ValueError):
                load_portfolio_head(directory, forged_file_receipt)

    def test_prediction_has_only_numeric_feature_input_and_parameters_are_owned(self):
        values = np.ones(3); weights = np.zeros((3, 5)); intercept = np.arange(5, dtype=np.float64)
        head = PortfolioRidgeV4(values, values, weights, intercept, 4, 5)
        expected = head.predict(np.ones((1, 3), dtype=np.float64))
        values[:] = 20.; weights[:] = 10.; intercept[:] = 8.
        np.testing.assert_array_equal(head.predict(np.ones((1, 3), dtype=np.float64)), expected)
        with self.assertRaises(ValueError):
            head.weights[0, 0] = 3.
        for invalid in ({"source_id": 1}, np.array([1., 2., 3.]), np.ones((1, 3), dtype=np.int64)):
            with self.assertRaises(ValueError):
                head.predict(invalid)
        with self.assertRaises(TypeError):
            head.predict(np.ones((1, 3)), observer=lambda _: 1.)


if __name__ == "__main__":
    unittest.main()
