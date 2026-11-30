"""Three manufactured algebra/ablation controls; no private data or model."""
import unittest
import numpy as np
import affine_readout as R


def fixture():
    h = np.array([[1.0]])
    for _ in range(6):
        h = np.block([[h, h], [h, -h]])
    rng = np.random.default_rng(931)
    features = []
    for j in range(3):
        q, _ = np.linalg.qr(rng.normal(size=(6, 6)))
        x = np.concatenate([h[:, 1:4], h[:, 4 + j * 3:7 + j * 3]], axis=1)
        features.append((x @ q + rng.normal(size=6)).astype(np.float32))
    return features, rng.normal(size=(3, 6)).astype(np.float32), rng.normal(size=(3, 3, 6)).astype(np.float32)


class AffineReadoutControls(unittest.TestCase):
    def test_paired_spectral_signal_is_shared_and_shuffle_breaks_it(self):
        z, c, a = fixture()
        bank, meta = R.candidates(z, c, a)
        direct = R.embeddings(z, bank["JOINT"])
        self.assertLess(max(np.max(np.abs(direct[0] - row)) for row in direct[1:]), 2e-5)
        shuffled = R.embeddings(z, bank["SHUFFLE_0"])
        self.assertGreater(np.mean((shuffled[0] - shuffled[1]) ** 2), 0.01)
        self.assertEqual(meta["primary_fit"]["covariance_eigendecompositions"], 4)

    def test_minimum_gauge_preserves_real_function_and_reduces_parameter_move(self):
        z, c, a = fixture()
        means, proposed, _ = R.cca([x.astype(float) for x in z], 3)
        aligned, info = R.align_heads(a, proposed)
        reduced = np.stack([R.minimum_center(x, m, w)[0]
                            for x, m, w in zip(c, means, aligned)])
        self.assertLessEqual(info["aligned_delta_norm"], info["raw_delta_norm"] + 1e-12)
        self.assertLessEqual(np.linalg.norm(reduced - c), np.linalg.norm(means - c) + 1e-12)
        original = [(x.astype(float) - m) @ w.T for x, m, w in zip(z, means, proposed)]
        moved = [(x.astype(float) - m) @ w.T for x, m, w in zip(z, reduced, aligned)]
        norm = lambda x: x / np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-7)
        for j in range(3):
            for k in range(j + 1, 3):
                np.testing.assert_allclose(norm(original[j]) @ norm(original[k]).T,
                                           norm(moved[j]) @ norm(moved[k]).T, atol=2e-12)
        rank_deficient = np.array([[1., 0., 0.], [2., 0., 0.]])
        center, detail = R.minimum_center(np.array([0., 5., 9.]), np.array([3., 7., 2.]), rank_deficient)
        np.testing.assert_allclose(center, [3., 5., 9.], atol=1e-12)
        self.assertEqual(detail["rank"], 1)

    def test_factorial_blocks_norm_matched_controls_and_no_input_mutation(self):
        z, c, a = fixture()
        before = [x.tobytes() for x in [*z, c, a]]
        bank, _ = R.candidates(z, c, a)
        np.testing.assert_array_equal(bank["CENTER"]["heads"], a)
        np.testing.assert_array_equal(bank["HEAD"]["centers"], c)
        np.testing.assert_array_equal(bank["JOINT"]["centers"], bank["CENTER"]["centers"])
        np.testing.assert_array_equal(bank["JOINT"]["heads"], bank["HEAD"]["heads"])
        for seed in (0, 1, 2):
            for key, original in (("centers", c), ("heads", a)):
                for view in range(3):
                    np.testing.assert_allclose(
                        np.linalg.norm(bank["RANDOM_" + str(seed)][key][view] - original[view]),
                        np.linalg.norm(bank["JOINT"][key][view] - original[view]), rtol=2e-6, atol=1e-6)
        self.assertEqual(before, [x.tobytes() for x in [*z, c, a]])
        balanced = np.concatenate([np.eye(3), -np.eye(3)]).astype(np.float32)
        zero_center = np.zeros((3, 3), dtype=np.float32)
        zero_center[0, 0] = -0.0
        head = np.tile(np.eye(2, 3), (3, 1, 1)).astype(np.float32)
        _, sign_meta = R.candidates([balanced] * 3, zero_center, head)
        self.assertEqual(sign_meta["deltas"]["KEEP"]["changed_center_words"], 0)
        self.assertEqual(sign_meta["deltas"]["CENTER"]["changed_center_words"], 1)
        with self.assertRaisesRegex(ValueError, "finite"):
            R.candidates([z[0] * np.nan, *z[1:]], c, a)
