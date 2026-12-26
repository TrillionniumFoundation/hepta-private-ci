from fractions import Fraction as F
from itertools import permutations
import os
from pathlib import Path
import unittest
import numpy as np
import anchor_bounds as b
import anchor_cost as c
import anchor_exact as e


class Common(unittest.TestCase):
    def test_normal(self):
        x = np.array([[1.,2.,.5],[.5,-.25,.5]])
        y = np.array([1.,-1.])
        for reg in (.1,1.,10.):
            expected = np.linalg.solve(x.T@x+reg*np.eye(3),x.T@y)
            np.testing.assert_allclose(next(c.direct(x,y,reg)),expected,atol=1.e-12)
            it = c.cg(x,y,reg)
            for _ in range(2):
                last = next(it)
            np.testing.assert_allclose(last,expected,atol=1.e-12)

    def test_exact(self):
        x,y = np.array([[1.]]),np.array([1.])
        source = [e.prepare(x,y)]
        for g in (.125,.5,1.,-.25):
            proof = e.certify(source,[np.array([g])],1.)
            self.assertLessEqual(F(proof["lower"]),F(1,2))
            self.assertEqual(F(proof["cost"]),F(g)**2+(F(g)-1)**2)
            self.assertEqual(proof["passed"],g==.5)

    def test_results(self):
        measured = b.read("anchor_cost.json")
        exact = b.read("anchor_exact.json")
        for k,rows in measured.items():
            for i,trial in enumerate(rows):
                proof = exact[k]["cases"][i]
                self.assertEqual(trial["reg"],proof["reg"])
                interval = b.bounds(proof)
                for method,m in trial["arms"].items():
                    t = proof["arms"][method]
                    self.assertEqual(t["hash"],m["hash"])
                    self.assertEqual(t["passed"],m["passed"])
                    lo,hi = interval[method]
                    self.assertLessEqual(lo,hi)
                    if m["passed"]:
                        self.assertLessEqual(hi,F(1,10000))
                    else:
                        self.assertGreater(lo,F(1,10000))
                        self.assertEqual(m["steps"],c.LIMIT[method])
        self.assertEqual(b.report(),b.read("anchor_bounds.json"))

    def test_clocks(self):
        for rows in b.read("anchor_cost_ns.json").values():
            self.assertEqual(list(permutations(c.METHODS)),[tuple(row["order"]) for row in rows])
            for row in rows:
                self.assertEqual(sorted(x["reg"] for x in row["data"]),list(c.a.LAMBDAS))

    @unittest.skipUnless(os.environ.get("TINY"),"model absent")
    def test_full(self):
        self.assertEqual(c.search(Path(os.environ["TINY"])),b.read("anchor_cost.json"))
