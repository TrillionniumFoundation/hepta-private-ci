import unittest
from tree_transfer import select,check_code,primary_bounds
from tree_context_trial import reduce
from tree_context import ARMS
import numpy as np


class SelectionTest(unittest.TestCase):
    def test_exclusions(self):
        a = b"a"*16
        b = b"b"*16
        items = {1:("x",[a]*6),2:("y",[a]*5+[b]),3:("z",[b]*5+[b"a"])}
        rows,counts = select(items,{b})
        self.assertEqual([1],[r[0] for r in rows])
        self.assertEqual(counts,{"duplicate":1,"short":1})

    def test_code(self):
        check_code()

    def test_paired_endpoints(self):
        held = np.array([True,False,True,False])
        rec = []
        for i in range(4):
            base = np.zeros((24,7))
            base[:,:2] = 1.
            level = {k:base.copy() for k in ARMS}
            level["KD"][:,:2] -= (i+1)/8
            level["KD"][:,3:5] += 1./4
            rec.append(level)
        trial = reduce(rec,held)
        trial["panel"] = "constant"
        r = primary_bounds(rec,held,trial)
        self.assertEqual(r["comparisons"],[24,8,8])
        expected = [-.125]*6+[-.5]*2+[-.25]*2
        for v in r["detail"].values():
            self.assertEqual(v["upper"],expected)
            self.assertEqual(v["n_different"],[2]*10)
        self.assertEqual(r["rank"],163636)
