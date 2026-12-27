"""Tiny decision checks without any archived successor."""
import unittest
import numpy as np
from .actions import reduce, vote


class Decisions(unittest.TestCase):
    def test_longest(self):
        rows = np.array([[1, 2, 3, 4, 5, 6, 0],[1, 7, 8, 9, 10, 11, 1]], dtype=np.uint8)
        x = np.array([[1, 0, 0, 0, 0, 0],[1, 7, 0, 0, 5, 0],[0]*6], dtype=np.uint8)
        self.assertEqual(vote(rows, x).tolist(), [0, 1, 0])

    def test_no_charge_for_certain_silence(self):
        x = np.array([[1, 2, 2],[0, 2, 1],[0, 0, 0]], dtype=np.uint8)
        y = np.array([0,1,0], dtype=np.uint8)
        self.assertEqual(reduce(x,y).tolist(), [[1,1,0,1,1,1,0],[1,0,1,1,1,0,1],[1,0,0,0,0,0,0]])

    def test_illegal_commitment(self):
        for bare, early, cold in ((0,2,1),(2,0,1),(2,1,0),(1,1,1)):
            with self.assertRaises(ValueError):
                reduce(np.array([[0,bare,early]], dtype=np.uint8), np.array([cold], dtype=np.uint8))
