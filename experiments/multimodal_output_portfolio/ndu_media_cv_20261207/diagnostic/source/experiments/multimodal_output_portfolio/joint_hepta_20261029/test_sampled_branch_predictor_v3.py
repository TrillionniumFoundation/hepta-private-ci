"""Public-only fit, grouped validation and exact frozen predictor restoration."""

from pathlib import Path
import tempfile
import unittest

import numpy as np

from .sampled_branch_predictor_v3 import (
    PublicRidge, fit_public_ridge, load_head, save_head, source_cross_validation,
)


class PublicRidgeTests(unittest.TestCase):
    def test_fit_satisfies_penalized_normal_equations_in_both_solvers(self):
        rng = np.random.default_rng(283)
        for n, width in ((18, 5), (8, 17)):
            features = rng.normal(size=(n, width)); features[:, -1] = .1
            target = .5 + .04 * rng.normal(size=(n, 5))
            head = fit_public_ridge(features, target)
            x = (features - head.mean) / head.scale
            gradient = x.T @ (head.predict(features) - target) / n + head.ridge * head.weights
            np.testing.assert_allclose(gradient, 0., atol=1e-11)
            np.testing.assert_allclose((head.predict(features) - target).mean(axis=0), 0., atol=1e-13)
            self.assertEqual(head.scale[-1], 1.)
            np.testing.assert_array_equal(head.weights[-1], np.zeros(5))

    def test_source_folds_hold_entire_source_and_fit_their_own_normalizer(self):
        sources = np.repeat(np.arange(8), 3)
        features = np.stack((sources + .2, np.arange(24) / 13), axis=1).astype(np.float64)
        target = np.repeat((.2 + np.arange(24)[:, None] / 100), 5, axis=1)
        result = source_cross_validation(features, target, sources)
        for fold, receipt in enumerate(result["fold_receipts"]):
            held = sources % 4 == fold
            fit = fit_public_ridge(features[~held], target[~held])
            self.assertEqual(receipt["head"], fit.receipt())
            self.assertTrue(set(receipt["fit_sources"]).isdisjoint(receipt["held_sources"]))
            np.testing.assert_array_equal(result["predictions"][held], fit.predict(features[held]))
        # Changing only fold-0 labels cannot change its own held-out predictions.
        changed = target.copy(); changed[sources % 4 == 0] += 10
        repeated = source_cross_validation(features, changed, sources)
        np.testing.assert_array_equal(result["predictions"][sources % 4 == 0],
                                      repeated["predictions"][sources % 4 == 0])
        self.assertFalse(result["hyperparameter_selection"])

    def test_inputs_are_owned_and_predict_has_no_target_or_source_argument(self):
        features = np.arange(30, dtype=np.float64).reshape(10, 3)
        target = np.ones((10, 5), dtype=np.float64)
        head = fit_public_ridge(features, target)
        before = head.predict(features.copy())
        target[:] = 999.
        np.testing.assert_array_equal(before, head.predict(features))
        with self.assertRaises(ValueError):
            head.weights[0, 0] = 7.
        with self.assertRaises(TypeError):
            head.predict(features, source_id=2)
        with self.assertRaises(TypeError):
            head.predict(features, target=target)
        np.testing.assert_array_equal(head.actions(features), np.zeros(10, dtype=np.int64))

    def test_saved_head_restores_exact_predictions_and_rejects_tampering(self):
        rng = np.random.default_rng(11)
        features = rng.normal(size=(12, 7)); target = .5 + rng.random((12, 5))
        head = fit_public_ridge(features, target)
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary) / "head"
            receipt = save_head(directory, head)
            loaded = load_head(directory, receipt)
            np.testing.assert_array_equal(head.predict(features), loaded.predict(features))
            path = directory / "PARAMETERS.npz"
            path.write_bytes(path.read_bytes() + b"changed")
            with self.assertRaisesRegex(ValueError, "bytes changed"):
                load_head(directory, receipt)


if __name__ == "__main__":
    unittest.main()
