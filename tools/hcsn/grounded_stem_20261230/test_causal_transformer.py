"""Independent checks for the direct Transformer and matched input protocol."""
import unittest

import numpy as np

from . import causal_pairs as series
from . import causal_transformer as ct


class TransformerTests(unittest.TestCase):
    def test_prefix_equivalence(self):
        x = series.paired()
        w = ct.direct()
        pred, weights = ct.forward(x, w, trace=True)
        self.assertEqual(series.score(x, pred)["correct"], 310)
        self.assertGreater(ct.algebra()["real_pre_saturation_min"], 1)
        self.assertTrue(np.all(np.triu(weights, k=1) == 0))
        np.testing.assert_allclose(weights.sum(-1), 1, atol=2e-7, rtol=0)
        self.assertGreater(float(np.max(abs(weights[:, -1] - 1 / 16))), 0.01)
        for t in range(1, 17):
            single = ct.forward(x[:, :t], w)
            np.testing.assert_allclose(single, pred[:, :t], atol=2e-5, rtol=0)

    def test_interventions(self):
        x = series.paired()
        for key in ("value", "ff2"):
            w = ct.direct()
            w[key].fill(0)
            self.assertEqual(series.score(x, ct.forward(x, w))["correct"], 16)
        # At each position the two sign variants share the entire nuisance stream.
        np.testing.assert_equal(x[:, :, 1:], np.broadcast_to(x[:1, :, 1:], x[:, :, 1:].shape))
        x[:, :, 0] = 0
        self.assertLess(float(abs(ct.forward(x, ct.direct())).max()), 0.2)

    def test_one_head_reference(self):
        # FP64 reconstruction for one sample, one query at a time.
        # Given exact +/- pairs the layer means vanish algebraically.
        x = series.paired()[-1:].astype(np.float64)
        out = []
        keys = []
        for i, row in enumerate(x[0]):
            norm2 = 2 * (row @ row + 1 + np.sin(i)**2)
            denom = np.sqrt(norm2 / 72 + 1e-5)
            keys.append(np.r_[row, 1, np.sin(i)] / denom)
            k = np.stack(keys)
            logits = (k @ k[-1]) * 2 / (16 * np.sqrt(72))
            prob = np.exp(logits - np.max(logits))
            v = (prob / prob.sum()) @ k[:, 0]
            scaled = 256 * v / np.sqrt((norm2 + 2 * v * v) / 72 + 1e-5)
            ff = np.clip(scaled, -1, 1)
            out.append(ff / np.sqrt((norm2 + 2 * v * v + 2 * ff * ff) / 72 + 1e-5))
        np.testing.assert_allclose(out, ct.forward(x.astype("<f4"), ct.direct())[0],
                                   atol=2e-5, rtol=0)

    def test_shapes(self):
        x = series.paired()[:1]
        for bad in (x[:, :0], x.astype(np.float64), x[:, :, :-1], x * np.nan, x * 2):
            with self.assertRaises(ValueError):
                ct.forward(bad, ct.direct())


if __name__ == "__main__":
    unittest.main()
