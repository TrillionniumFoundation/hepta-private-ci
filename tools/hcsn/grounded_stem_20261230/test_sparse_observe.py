from itertools import combinations
import unittest
import numpy as np
from . import sparse_observe as s


def direct(rem):
    return min((d,i) for i,d in enumerate(rem) if d)[1],0


def check(t,chooser=direct):
    n=len(t)
    b=t@s.basis(n)
    got,report=s.recover(n,lambda i,j:int(b[i,j]),chooser)
    assert set(got)==set(zip(*np.nonzero(np.triu(t))))
    assert report["scalar_readings"]==n+len(got)-report["forced_edges"]
    return report


class SparseTest(unittest.TestCase):
    def test_all_five(self):
        i,j=np.triu_indices(5,1)
        for mask in range(1024):
            t=np.zeros((5,5),bool)
            t[i,j]=t[j,i]=(mask>>np.arange(len(i)))&1
            check(t)
    def test_newton(self):
        for d in range(1,6):
            for xs in combinations([0,1,2,39,119,250,253,254,255],d):
                self.assertEqual(s.roots([sum((v+1)**j for v in xs) for j in range(1,d+1)],256),list(xs))
    def test_reject(self):
        for xs in [[2,2],[300],[1,1,1],[1.25],[-1],[0],[1]*6]:
            with self.assertRaises(ValueError):
                s.roots(xs,256)
        with self.assertRaisesRegex(ValueError,"core"):
            check(np.kron([[0,1],[1,0]], np.ones((6,6),bool)))
        with self.assertRaises(ValueError):
            s.recover(5,lambda i,j:1)
    def test_hia(self):
        self.assertEqual(s.pick([3]*66+[1,1]),(66,3))
        self.assertGreater(check(np.abs(np.subtract.outer(np.arange(9),np.arange(9)))==1,s.pick)["hia_calls"],0)
    def test_complete(self):
        r=check(~np.eye(256,dtype=bool))
        self.assertEqual(r["scalar_readings"],256)
