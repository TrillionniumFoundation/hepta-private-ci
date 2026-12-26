"""Synthetic tests only. Actual timing requires a separate explicit benchmark command."""
from collections import Counter
from itertools import permutations
import unittest

import numpy as np

from .. import fit
from ..context.explore import evidence
from .methods import METHODS,equivalent,combine,size,schedule


class Readout(unittest.TestCase):
    def test_equivalent_all_sizes(self):
        rng = np.random.default_rng(111)
        for n in range(42):
            x = rng.integers(0,2,size=(41,8)).astype(bool)
            z = np.array([fit.hand(row) for row in x])
            z[n:] = -1
            for labels in (z,np.where(z<0,-1,rng.integers(0,512,size=41))):
                frames = [equivalent(method,x,labels) for method in ("E","D","P")]
                self.assertEqual(len(set(frames)),1)
                self.assertEqual(len(frames[0]),21)
                first = equivalent("P",x[::2],labels[::2])
                second = equivalent("D",x[1::2],labels[1::2])
                combined,_ = combine("P",[first,second])
                np.testing.assert_array_equal(combined,evidence(x,labels))

    def test_schedule_and_prior_order(self):
        positions,predecessor,first = Counter(),Counter(),Counter()
        for block in range(8):
            row = schedule(block)
            self.assertEqual(set(row),set(METHODS))
            predecessor.update(zip(row,row[1:]))
            for i,m in enumerate(row):
                positions[m,i] += 1
                first[m,(i+block//4)%2] += 1
        self.assertEqual(set(positions.values()),{2})
        self.assertEqual(set(first.values()),{4})
        self.assertEqual(set(predecessor),set(permutations(METHODS,2)))
        self.assertEqual(set(predecessor.values()),{2})

    def test_neural_message(self):
        init = np.ones(441,dtype="<f8")
        def make(n):
            return bytes(21)+bytes([n])+(init*n).tobytes()
        self.assertEqual(len(make(1)),size("M"))
        _,out = combine("M",[make(1),make(3)])
        np.testing.assert_array_equal(out,np.full(441,2.5))
