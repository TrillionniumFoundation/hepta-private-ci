"""Independent finite controls; not natural-text performance evidence."""
import unittest
import numpy as np
from quadratic_readout import QuadraticStatistics, REGULARIZER


def moments(blocks, width, classes):
    data = dict(count=np.array(0, dtype=np.int64), x=np.zeros(width),
                xx=np.zeros((width, width)), xy=np.zeros((width, classes)),
                counts=np.zeros(classes), minimum=np.full(width, np.inf),
                maximum=np.full(width, -np.inf))
    for h, y in blocks:
        data["count"] += y.size
        data["x"] += h.sum(axis=0)
        data["xx"] += h.T @ h
        for row, label in zip(h, y):
            data["xy"][:, label] += row
            data["counts"][label] += 1
        data["minimum"] = np.minimum(data["minimum"], h.min(axis=0))
        data["maximum"] = np.maximum(data["maximum"], h.max(axis=0))
    return data


def augmented_least_squares(features, labels, classes):
    # Tiny independent fixtures only; no dense truth is built for real text.
    truth = np.eye(classes)[labels]
    mean = truth.mean(axis=0)
    n, width = features.shape
    design = np.vstack((features / np.sqrt(n), np.sqrt(REGULARIZER) * np.eye(width)))
    target = np.vstack(((truth - mean) / np.sqrt(n), np.zeros((width, classes))))
    return np.linalg.lstsq(design, target, rcond=None)[0]


class QuadraticControls(unittest.TestCase):
    def fixture(self, constant=False):
        rng = np.random.default_rng(30017)
        h = rng.normal(size=(48, 3))
        if constant:
            h[:, 1] = 5
        y = rng.integers(0, 3, size=48)
        blocks = [(h[i:i + 8], y[i:i + 8]) for i in range(0, 48, 8)]
        stats = QuadraticStatistics(moments(blocks, 3, 3))
        affine = augmented_least_squares((h - stats.mean_h) / stats.scale_h, y, 3)
        for block in blocks:
            stats.add(*block)
        return h, y, stats.fit(affine)

    def test_streaming_moments_agree_with_augmented_design_svd(self):
        h, y, model = self.fixture()
        phi = model.features(h)
        dense = augmented_least_squares(phi, y, 3)
        np.testing.assert_allclose(model.weight, dense, atol=2e-9, rtol=2e-9)
        np.testing.assert_allclose(model.gram, phi.T @ phi / len(y), atol=2e-14, rtol=2e-14)
        direct = np.mean(np.sum((model.scores(h) - np.eye(3)[y]) ** 2, axis=1))
        self.assertLess(abs(direct - model.diagnostics["raw_training_loss_from_moments"]), 1e-12)
        self.assertLessEqual(model.diagnostics["penalized_training_objective"],
                             model.diagnostics["original_affine_penalized_objective"] + 1e-10)

    def test_exact_constant_coordinates_and_pair_order(self):
        h, y, model = self.fixture(constant=True)
        phi = model.features(h)
        z = (h - model.mean_h) / model.scale_h
        expected = np.column_stack([z[:, i] * z[:, j] for i in range(3) for j in range(i, 3)])
        np.testing.assert_array_equal(phi[:, 3:], (expected - model.mean_q) / model.scale_q)
        np.testing.assert_array_equal(phi[:, [1, 4, 6, 7]], np.zeros((48, 4)))
        np.testing.assert_allclose(model.weight, augmented_least_squares(phi, y, 3), atol=2e-9, rtol=2e-9)

    def test_same_complete_old_moments_do_not_identify_quadratic_target(self):
        h = np.array([-2, -2, -1, -1, 1, 1, 2, 2], dtype=np.float64)[:, None]
        labels = [np.array([1, 1, 0, 0, 0, 0, 1, 1]), np.array([1, 0, 1, 0, 1, 0, 1, 0])]
        originals = [moments([(h, y)], 1, 2) for y in labels]
        for key in originals[0]:
            self.assertEqual(originals[0][key].dtype, originals[1][key].dtype)
            self.assertEqual(originals[0][key].tobytes(), originals[1][key].tobytes())
        fits = []
        for original, y in zip(originals, labels):
            stats = QuadraticStatistics(original)
            stats.add(h, y)
            fits.append(stats.fit(np.zeros((1, 2))))
        self.assertLess(fits[0].diagnostics["raw_training_loss_from_moments"], 1e-10)
        self.assertAlmostEqual(fits[1].diagnostics["raw_training_loss_from_moments"], .5, places=13)
        self.assertGreater(np.linalg.norm(fits[0].cross - fits[1].cross), .1)

    def test_mismatched_replay_is_rejected_before_solve(self):
        h, y = np.arange(8, dtype=np.float64)[:, None], np.arange(8, dtype=np.int64) % 2
        stats = QuadraticStatistics(moments([(h, y)], 1, 2))
        stats.add(h + 1, y)
        with self.assertRaisesRegex(ValueError, "moment replay"):
            stats.fit(np.zeros((1, 2)))

    def test_raw_moment_identity_preserves_signed_zero(self):
        h, y = np.array([-1., 1.])[:, None], np.array([0, 1])
        original = moments([(h, y)], 1, 2)
        original["x"][0] = -0.
        stats = QuadraticStatistics(original)
        stats.add(h, y)
        with self.assertRaisesRegex(ValueError, "moment replay"):
            stats.fit(np.zeros((1, 2)))

    def test_limits_and_invalid_blocks_do_not_add_exposure(self):
        h, y = np.array([-1., 1.])[:, None], np.array([0, 1])
        stats = QuadraticStatistics(moments([(h, y)], 1, 2))
        for bad_h, bad_y in [(h, y.astype(float)), (h, np.array([0, 2])),
                              (np.array([[np.nan], [1.]]), y),
                              (np.zeros((513, 1)), np.zeros(513, dtype=np.int64))]:
            with self.assertRaises(ValueError):
                stats.add(bad_h, bad_y)
            self.assertEqual(stats.count, 0)
        stats.add(h, y)
        with self.assertRaisesRegex(ValueError, "excess exposure"):
            stats.add(h, y)
        stats.fit(np.zeros((1, 2)))
        with self.assertRaisesRegex(ValueError, "one fixed solve"):
            stats.fit(np.zeros((1, 2)))

    def test_full_declared_feature_and_label_dimensions(self):
        rng = np.random.default_rng(30030)
        h = rng.normal(size=(512, 32))
        y = np.arange(512, dtype=np.int64) % 256
        stats = QuadraticStatistics(moments([(h, y)], 32, 256))
        stats.add(h, y)
        model = stats.fit(np.zeros((32, 256)))
        self.assertEqual(model.weight.shape, (560, 256))
        self.assertEqual(model.gram.shape, (560, 560))
        scores = model.scores(h)
        direct = np.mean(np.sum(scores * scores, axis=1) - 2 * scores[np.arange(512), y] + 1)
        self.assertLess(abs(direct - model.diagnostics["raw_training_loss_from_moments"]), 1e-8)
        self.assertLessEqual(model.diagnostics["relative_normal_residual"], 1e-8)

    def test_missing_rows_and_wrong_original_dtype_refuse_fit(self):
        h, y = np.array([-1., 1.])[:, None], np.array([0, 1])
        original = moments([(h, y)], 1, 2)
        stats = QuadraticStatistics(original)
        with self.assertRaisesRegex(ValueError, "fully replayed"):
            stats.fit(np.zeros((1, 2)))
        original["xy"] = original["xy"].astype(np.float32)
        with self.assertRaisesRegex(ValueError, "retain float64"):
            QuadraticStatistics(original)


if __name__ == "__main__":
    unittest.main(verbosity=2)
