from fractions import Fraction as F
import unittest
import numpy as np

from .score import metrics,decode_bits,judge,PRIMARY


class Score(unittest.TestCase):
    def test_active_and_cold(self):
        count=np.array([[0],[0],[1],[0]])
        rows=[(False,4,np.array([4,0,0,0]),np.zeros_like(count),np.array([0])),
              (True,1,np.array([0,0,1,0]),count,np.array([1]))]
        item=metrics(rows,0,24)
        self.assertEqual(item[:4],(2,4,F(1,2),F(1,2)))
        self.assertEqual(item[-3:],(4,F(10,24),F(4,24)))

    def test_vote_requires_hit(self):
        with self.assertRaises(ValueError):
            decode_bits(bytes([1])+bytes(11))

    def test_two_source_tie_denied(self):
        panels=[[0]*16 for i in range(28)]
        panels[PRIMARY][0]=2
        self.assertTrue(judge(panels,1)[-1])
        panels[PRIMARY-2][0]=2
        self.assertFalse(judge(panels,1)[-1])
