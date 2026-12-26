import json
from fractions import Fraction as F
from pathlib import Path
import unittest
import numpy as np
from e6_matrix import features
from e6_rank import modular, pivots, structure, exact_shifts, PRIME


class Rank(unittest.TestCase):
    def test_prime_lift(self):
        x = np.diag([1.,2.,2.**-1074,-0.0])
        self.assertEqual(len(pivots(x)[0]),3)
        self.assertEqual(int(modular(x)[2,2])*pow(2,1074,PRIME)%PRIME,1)
        # A zero residue can hide a nonzero minor, so use this only for lower bounds.
        self.assertEqual(len(pivots(np.array([[float(PRIME)]]))[0]),0)
        q = np.array([[0.,-1.],[2.,1.],[4.,2.]])
        rows,cols,product = pivots(q)
        self.assertEqual((rows,cols,product),([1,0],[0,1],PRIME-2))

    def test_block_structure(self):
        f = np.zeros((3,49))
        f[:,-1] = 1.
        f[0,0],f[1,1],f[2,2] = 1.,2.,3.
        tags = np.array([[1,-1,0],[0,-1,0],[0,0,1.]])
        a = (tags[:,:,None]*f[:,None,:]).reshape(-1,147)
        self.assertTrue(np.array_equal(features(a)[0],f))
        self.assertEqual(structure(a)["block_unique"],[1,2,1])
        a[0,60] = .25
        self.assertRaises(ValueError,features,a)

    def test_saved(self):
        u = 1.0
        v = np.nextafter(u,2.)
        gap = exact_shifts(np.asarray([[-1.,.5],[1.,1.]]),[0.,0.],[u,u],[v,u])
        self.assertEqual(gap["violated"],1)
        self.assertEqual(F(gap["minimum_slack"]),-F(1,2**52))

    def test_released(self):
        p = json.loads(Path(__file__).with_name("e6_rank.json").read_bytes())
        self.assertEqual(p["prime"],PRIME)
        for name,d in [("old_occupancy",109),("safety",147)]:
            q = p["equality"][name]
            for label,n in (("features",49),("comparisons",d)):
                r=q[label]
                self.assertEqual((r["lower"],r["upper"],len(set(r["columns"])),len(set(r["rows"]))),
                                 (n,n,n,n))
                self.assertTrue(0<r["ordered_minor_mod_p"]<PRIME)
            check=[v for t in p["anchor_tests"][name].values() for v in t]
            self.assertEqual(len(check),4)
            self.assertTrue(all(v["implied_zero"] for v in check))
        self.assertEqual(p["saved_direct_wait"]["safety"]["violated"],14)
