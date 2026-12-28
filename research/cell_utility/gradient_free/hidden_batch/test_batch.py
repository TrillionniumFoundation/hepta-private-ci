from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from ..hidden_clustering.test_protocol import training
from ..hidden_federated import wire as w
from . import audit, batch, harness, ledger


class Exclusion(unittest.TestCase):
    def test_constructive_cases_and_ties(self):
        for c in ((7, 7, 7), (5, 6, 5), (6, 5, 7), (8, 7, 7), (11, 8, 7), (10, 8, 5),
                  (20, 10, 18), (8, 32, 40), (2501, 1000, 3), (1, 2, 5)):
            for target in range(3):
                v = batch.choose(c, target)
                self.assertTrue(batch.legal(c, target, v))
                self.assertEqual(sum(v), batch.oracle(c, target))
                self.assertLessEqual(sum(v), 15)
        self.assertEqual(sum(batch.choose((10, 8, 5), 0)), 15)
        for c, t in (((3, 3, 1), 0), ((12, 0, 1), 1), ((-2, 9, 2), 2)):
            with self.assertRaises(ValueError):
                batch.choose(c, t)

    def test_arbitrary_counts(self):
        rng = np.random.default_rng(91)
        for _ in range(2000):
            c = tuple(rng.integers(0, 400, size=3).tolist())
            for t, val in enumerate(c):
                if val and sum(c) >= 8:
                    self.assertTrue(batch.legal(c, t, batch.choose(c, t)))

    def test_reject_old_ledger_and_replay(self):
        with TemporaryDirectory() as root:
            flags = ledger.negatives(Path(root))
        self.assertTrue(flags["foreign"])
        self.assertTrue(all(flags.values()))

    def test_local_sequence_fresh_recomputation(self):
        x, y, owners = training(1200)
        member, masks, proof, single, target = audit.history(x, y, owners, 11)
        self.assertEqual(len(member), len(x))
        self.assertEqual(int(masks[0].sum())-1, len(target))
        self.assertTrue(np.isfinite(single[0]).all())
        self.assertGreaterEqual(proof["interval_min"], 8)
        self.assertGreaterEqual(proof["joint"]["minimum"], 8)
        for first, later in zip(masks, masks[1:]):
            self.assertTrue(np.all(first >= later))

    def test_trusted_model_payload(self):
        x, y, owners = training(1200)
        pool = w.Pool(4)
        try:
            harness.start_workers(pool)
            pool.install(x, y, [np.flatnonzero(owners == j) for j in range(4)])
            with TemporaryDirectory() as root:
                for step in (0, 1):
                    model, receipt = harness.train(pool, Path(root)/"stage.db", 11, step)
                    self.assertEqual(receipt["model_bytes"], w.WEIGHTS*8)
                    self.assertEqual(sum(v.nbytes for v in model), w.WEIGHTS*8)
                    self.assertEqual(receipt["traffic"], harness.expected(4))
        finally:
            self.assertFalse(any(pool.close()))
