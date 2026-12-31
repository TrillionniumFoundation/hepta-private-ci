"""Exercise update budgets on actual deployment bytes, after F32 conversion."""
import unittest

import numpy as np

from .model import FAMILIES, Stem


class StoredEditTests(unittest.TestCase):
    def setUp(self):
        model = Stem.direct()
        self.model = model.replace_readout(np.zeros_like(model.readout))
        size = self.model.readout.shape[1]
        self.features = np.zeros((1, size))
        self.features[0, 0] = 1.
        self.protected = np.zeros((1, size))
        self.protected[0, 1] = 1.

    def test_f32_round_up_cannot_escape_f64_budget(self):
        before = self.model.dumps()
        targets = np.array([[1.-1e-8, 0., 0., 0.]])
        with self.assertRaisesRegex(ValueError, "stored F32 candidate exceeds"):
            self.model.edit(FAMILIES[0], self.features, targets, self.protected,
                            max_norm=1.-5e-9)
        self.assertEqual(self.model.dumps(), before)

    def test_exact_boundary_and_no_change_keep_deployment_budget(self):
        for target in (0., .5, 1.):
            with self.subTest(target=target):
                targets = np.array([[target, 0., 0., 0.]])
                model, metrics = self.model.edit(
                    FAMILIES[0], self.features, targets, self.protected,
                    max_norm=max(target, 1e-10))
                actual = model.readout.astype(np.float64)-self.model.readout
                self.assertEqual(float(np.linalg.norm(actual)), target)
                self.assertEqual(metrics["stored_update_norm"], target)
                self.assertEqual(metrics["stored_protect_error"], 0.)
                self.assertEqual(Stem.loads(model.dumps()).readout.tobytes(),
                                 model.readout.tobytes())


if __name__ == "__main__":
    unittest.main()
