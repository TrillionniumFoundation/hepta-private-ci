from itertools import product
import unittest
import numpy as np

from massive_guard import ROOT,body,evaluate,gate,support


class Guard(unittest.TestCase):
    def test_every_small_support(self):
        before,after,y = np.asarray(list(product(range(4),repeat=3)),dtype=int).T
        for mask in range(16):
            active = support(np.asarray([j for j in range(4) if mask&(1<<j)],dtype=int))
            outside = ~active[y]
            for both in (True,False):
                a = gate(before,after,active,both)
                allow = active[before]&(active[after] if both else True)
                self.assertTrue(np.array_equal(a,np.where(allow,after,before)))
                self.assertFalse(np.any(outside&(before==y)&(a!=y)))
                if both:
                    self.assertTrue(np.array_equal((a==y)[outside],(before==y)[outside]))

    def test_revoke_last_sponsor(self):
        before = np.array([0,1,2])
        after = np.array([1,0,0])
        valid = support(np.array([0,0,1]))
        invalid = support(np.array([1]))
        self.assertEqual(gate(before,after,valid).tolist(),[1,0,2])
        self.assertEqual(gate(before,after,invalid).tolist(),before.tolist())
        for x in (np.array([-1]),np.array([60]),np.array([2.]),np.array([[1]])):
            with self.assertRaises(ValueError):
                support(x)

    def test_actions_and_subsets(self):
        r,p,e = evaluate()
        self.assertEqual(len(e["witnesses"]),8)
        self.assertEqual(len(e["edges"]),12)
        self.assertEqual(e["witnesses"]["0"]["guarded"],e["witnesses"]["0"]["direct"])
        for name,obj in [("guard",r),("guard_pairs",p),("guard_exit",e)]:
            self.assertEqual(body(obj)+b"\n",(ROOT/("massive_"+name+".json")).read_bytes())
