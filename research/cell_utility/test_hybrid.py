import struct
import unittest
from unittest.mock import patch

import numpy as np

import hybrid as h


class HybridTests(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(924)
        self.x = h.augment(self.rng.normal(size=(70, 6)))
        self.y = np.eye(10)[self.rng.integers(0, 10, len(self.x))]
        self.b = self.rng.normal(size=(7, 4))
        self.h = h.hidden(self.x, self.b)
        self.w = self.rng.normal(size=(5, 10))

    def test_joint_gradient_with_bias(self):
        gb, gw = h.gradients(self.x, self.h, self.y, self.b, self.w)
        for _ in range(4):
            db = self.rng.normal(size=self.b.shape)
            dw = self.rng.normal(size=self.w.shape)

            def value(d):
                b = self.b + d*db
                return h.loss(h.hidden(self.x, b), self.y, b, self.w + d*dw)

            fd = (value(1e-5)-value(-1e-5))/2e-5
            self.assertAlmostEqual(fd, np.sum(gb*db)+np.sum(gw*dw), places=6)

    def test_profiled_gradient(self):
        w = h.readout(self.h, self.y)
        gb, gw = h.gradients(self.x, self.h, self.y, self.b, w)
        np.testing.assert_allclose(gw, 0, atol=1e-13)
        for _ in range(4):
            direction = self.rng.normal(size=self.b.shape)

            def value(scale):
                b = self.b + scale*direction
                hidden = h.hidden(self.x, b)
                return h.loss(hidden, self.y, b, h.readout(hidden, self.y))

            fd = (value(1e-5)-value(-1e-5))/2e-5
            self.assertAlmostEqual(fd, np.sum(gb*direction), places=7)

    def test_schur_scores_equal_full_refits(self):
        candidates = self.rng.normal(size=(7, 9))
        features = np.tanh(self.x @ candidates)
        rest = np.delete(self.h, 1, axis=1)
        scores = h.column_scores(rest, self.y, features, candidates)
        refits = []
        for candidate in candidates.T:
            b = self.b.copy()
            b[:, 1] = candidate
            x = h.hidden(self.x, b)
            refits.append(-2*len(x)*h.loss(x, self.y, b, h.readout(x, self.y)))
        np.testing.assert_allclose(scores-scores[0], np.array(refits)-refits[0], atol=1e-10)

    def test_reference_does_not_train_hidden_and_search_has_no_bp(self):
        data = self.x, self.y, self.x, self.y.argmax(axis=1)
        with patch.object(h, "gradients", side_effect=AssertionError("unexpected BP")):
            frozen = list(h.train(data, 5, "frozen", (0, 1, 9)))
            search = list(h.train(data, 5, "column_search", tuple(range(10))))
        self.assertEqual(frozen[0]["fit"], frozen[-2]["fit"])
        self.assertEqual(frozen[-1]["hidden_l2"], 0.)
        self.assertGreater(search[-1]["hidden_l2"], 0.)
        self.assertEqual(search[-1]["hidden_bp"], 0)
        self.assertTrue(np.all(np.diff([s["fit"] for s in search[:-1]]) <= 1e-12))

    def test_validation_does_not_change_model(self):
        for method in h.METHODS:
            outputs = [list(h.train((self.x, self.y, self.x, labels), 5, method, (0, 2, 5)))
                       for labels in (self.y.argmax(axis=1), np.zeros(len(self.x), dtype=int))]
            self.assertEqual(outputs[0][-1], outputs[1][-1])
            if method != "frozen":
                self.assertGreater(outputs[0][-1]["hidden_l2"], 0.)

    def test_retains_missed_threshold_and_first_crossing(self):
        records = [dict(dev_accuracy=a, fit=f) for a, f in ((.9, .2), (.95, .11), (.96, .05))]
        self.assertIsNone(h.first(records, (.98, None)))
        self.assertEqual(h.first(records, (.95, None)), 1)
        self.assertEqual(h.first(records, (.95, .10)), 2)

    def test_fixture_integrity(self):
        with self.assertRaisesRegex(ValueError, "archive"):
            h.decode(b"unexpected")
        header = struct.pack(">8sIII", b"HCSNI01\0", 1, 8, 10)
        with self.assertRaisesRegex(ValueError, "bad value"):
            h.fixture(header + bytes(160) + bytes([10]), 1)
        with self.assertRaisesRegex(ValueError, "unexpected"):
            h.fixture(header + bytes(160), 1)


if __name__ == "__main__":
    unittest.main()
