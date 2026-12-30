from pathlib import Path
import unittest
import numpy as np
from vowel_cell import P, update, evidence_rows, vowel_evidence, classify_edited
from vowel_eval import lock, summary


class Vowel(unittest.TestCase):
    def test_lock(self):
        self.assertEqual(len(lock()["vowel"]), 64)

    def test_domain(self):
        for old in range(-1, 10):
            self.assertEqual(update(old, False), old)
            self.assertEqual(update(old, True), 2 if old == 3 else old)

    def test_symmetry(self):
        z = np.sin(np.arange(31)/6)
        a, b = map(lambda x: np.array(evidence_rows(x)), (z, -z))
        np.testing.assert_array_equal(a[:, :3], -b[:, :3])
        self.assertTrue((np.array(evidence_rows([])) @ P["weights"] < 0).all())

    def test_bands(self):
        for freq, sign in ((1000, 1), (2100, -1)):
            x = np.sin(2*np.pi*freq*np.arange(2400)/8000)
            self.assertGreater(sign*vowel_evidence(x).mean(), .9)
            self.assertEqual(classify_edited(x)[0], classify_edited(-.5*x)[0])

    def test_moves(self):
        y = np.arange(10)
        a = np.arange(10)
        a[0] = a[2] = 3
        b = np.where(a == 3, 2, a)
        v = summary(y, b, a, b)
        self.assertEqual((v["changed"], v["correct"], v["both_wrong_changed"]), (3, 8, 1))
        with self.assertRaises(ValueError):
            summary(y, b, y, b)
