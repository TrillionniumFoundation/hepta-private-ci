import unittest

import numpy as np

from . import sparse_core as sc, sparse_stream as study


class OnlinePrototypes(unittest.TestCase):
    def test_add_remove_and_compare_fresh_statistics(self):
        chunks = []
        for j in range(7):
            labels = np.repeat(np.arange(10*j, 10*(j+1)), 4)
            texts = [f"item {i} in group {j}" for i in labels]
            chunks.append((texts, labels))
        test = ([f"item {i} in group {i//10}" for i in range(70)], np.arange(70))
        paths = study.replay(chunks, test, 96)
        for name, log in paths.items():
            self.assertEqual(len(log), 8)
            self.assertEqual(log[-1]["storage"]["sums"]["rows"], 60)
            self.assertEqual(log[-1]["checks"]["mismatched"], 0)
            self.assertEqual(log[-1]["features_ms"], 0.)
            if name == "cosine":
                for step in log[1:]:
                    self.assertEqual(step["checks"]["cosine_change"], 0.)

    def test_cannot_inject_mismatched_ledger(self):
        x = sc.features(sc.vectorizer(96), ["foo", "bar", "code", "more"])
        labels = np.arange(4)
        ledger = sc.Ledger("cosine")
        ledger.add(1, x, labels)
        head = sc.Head(ledger.merged(), "cosine")
        scores = head.predict(x)
        scores[0, 0] += .05
        with self.assertRaises(ArithmeticError):
            study.check(ledger, head, (x, labels), labels, scores, x, None)
        with self.assertRaises(ValueError):
            ledger.add(3, sc.features(sc.vectorizer(32), ["fresh"]), np.array([4]))
