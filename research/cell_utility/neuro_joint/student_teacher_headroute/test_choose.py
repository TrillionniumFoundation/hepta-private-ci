import unittest

import numpy as np

from . import score as b

a=b.a


class Route(unittest.TestCase):
    def test_grouping(self):
        counts=[1,2,4,5]*6
        for pair in a.sample(bytes(32),counts):
            self.assertEqual(pair[0][2:],pair[1][2:])
            for ids,loads,_,_ in pair:
                self.assertEqual(sorted(ids),sorted(list(range(4))*6))
                self.assertEqual(loads,[sum(c for c,i in zip(counts,ids,strict=True) if i==j) for j in range(4)])

    def test_unknown(self):
        case=["","line","unknown","Air","air","conflict"]
        out=a.policy(case,np.zeros((1,6)),np.ones((1,6)))
        self.assertEqual(out.tolist(),[[0,0,0,0,1,0]])

    def test_quote(self):
        route=np.zeros(217,dtype="u1")
        q=np.zeros((217,85),dtype="<i4")
        c=a.quote(0,1,q,route)
        self.assertEqual(c.tolist(),[30,6480,16,6526,216])

    def test_tail(self):
        self.assertFalse(b.lower(0))
        self.assertLessEqual(40*b.lower(64)**64,10**576)
        self.assertGreater(40*(b.lower(64)+1)**64,10**576)
