from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from ..hidden_clustering.test_protocol import training
from ..hidden_federated import wire as w
from . import audit, codec, harness, solve


class Codecs(unittest.TestCase):
    def test_float_and_integer_blocks(self):
        rng = np.random.default_rng(6)
        for fmt in codec.LEVELS:
            for a in (np.zeros(37), rng.normal(size=456), rng.normal(size=(97, 48))):
                if a.ndim == 2:
                    a[:, 10] = 0.
                body = codec.encode(a, fmt)
                decoded, bound = codec.decode(body, fmt, a.shape)
                np.testing.assert_array_equal(decoded, audit.quant(a, fmt))
                self.assertLessEqual(np.max(np.abs(a-decoded)), bound)
                with self.assertRaises(ValueError):
                    codec.decode(body[1:], fmt, a.shape)

    def test_malformed(self):
        with self.assertRaises(ArithmeticError):
            codec.encode(np.array([np.nan]), "i8")
        with self.assertRaises(ValueError):
            codec.decode(w.binary([1.])+bytes([128]), "i8", (1,))
        with self.assertRaises(ValueError):
            codec.decode(w.binary([0.])+bytes([1]), "i8", (1,))

    def test_projection_and_bound(self):
        rng = np.random.default_rng(1)
        t = rng.normal(size=(500, 2))
        x = t @ rng.normal(size=(2, 40))
        y = np.eye(10)[np.arange(len(x)) % 10]
        raw = x.T @ x
        truth = np.linalg.solve(raw+np.eye(40), x.T @ y)
        for fmt in codec.LEVELS:
            body = codec.pack_pair(x, y, fmt)
            stats, radius = codec.decode_pair(body, 40, fmt)
            result, info = solve.solve(stats, 40, radius, len(x), fmt != "f64")
            self.assertLessEqual(np.linalg.norm(result-truth), info["readout_bound"]+1e-8)
            if fmt == "i8":
                self.assertTrue(info["indefinite"])
                self.assertTrue(info["corrected"])

    def test_two_pass_workers_and_linear(self):
        x, y, owners = training(1020)
        pool = w.Pool(4)
        try:
            harness.launch(pool)
            pool.install(x, y, [np.flatnonzero(owners == j) for j in range(4)])
            with TemporaryDirectory() as root:
                for arm in ("one_i8", "linear_i16"):
                    models, meta = harness.train(pool, 29, arm, Path(root)/(arm+".db"))
                    self.assertEqual(len(models), 5)
                    for index, row in enumerate(meta["stages"]):
                        self.assertEqual(row["traffic"], harness.budget(arm, index))
                        self.assertEqual(row["traffic"]["exchanges"], 1+int(arm.startswith("one")))
        finally:
            self.assertFalse(any(pool.close()))
