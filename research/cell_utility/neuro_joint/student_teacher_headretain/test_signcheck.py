import unittest

import numpy as np

from . import signcheck as sc


class Mutual(unittest.TestCase):
    def test_signs(self):
        clauses=[[0],[85],[1,2]]
        self.assertIsNotNone(sc.branch(clauses,3,False)[0])
        self.assertIsNone(sc.branch(clauses,3,True)[0])

    def test_exhaustive(self):
        rng=np.random.default_rng(121)
        for _ in range(50):
            columns=[0,1,2,3,85,86,87,88]
            masks=rng.integers(1,256,size=14).tolist()
            groups=[[v for i,v in enumerate(columns) if k>>i&1] for k in masks]
            for mode in (True,False):
                answers=[j.bit_count() for j in range(256) if (not mode or not j&(j>>4))
                         and all(j&k for k in masks)]
                if answers:
                    self.assertIsNotNone(sc.branch(groups,min(answers),mode)[0])
                self.assertIsNone(sc.branch(groups,min(answers,default=9)-1,mode)[0])
