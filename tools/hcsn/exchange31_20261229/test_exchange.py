"""No external files. Synthetic checks for the delayed 2x2 exchange."""
from copy import deepcopy
from math import isclose, sumprod
import unittest

from linear import Agent, CORNERS, PRIOR, VARIANTS, best, check, direction, ridge_stats, solve, update
from family import Context, TRIALS, Tape, augment
from exchange import gates


class Tests(unittest.TestCase):
    def test_spd(self):
        a = [[4.,1.,2.],[1.,3.,.1],[2.,.1,3.]]
        b = [3.,2.,1.]
        x = solve(a,b)
        self.assertLess(max(abs(sumprod(v,x)-y) for v,y in zip(a,b)),1e-13)

    def test_box(self):
        self.assertEqual(best(ridge_stats()),PRIOR)
        self.assertEqual(best([1.,0.,1.,-1.,2.]),(0.,1.))
        self.assertEqual(best([1.,.25,1.,.5,1.5]),(.25,1.))
        self.assertRaises(ValueError,best,[1.,1.,1.,1.,1.])

    def test_updates(self):
        stats = ridge_stats()
        update(stats,[.2,.3,.4,.5],.4)
        a = best(stats)
        self.assertNotIn(a,CORNERS)
        self.assertNotEqual(a,PRIOR)
        self.assertRaises(ValueError,update,stats,[.2,.3,.4,.6],.4)

    def test_delayed(self):
        a = Agent("I1",ridge_stats())
        z = [1.]*20
        self.assertRaises(ValueError,a.settle,0,.8,False)
        p = a.issue(0,.3,z)
        self.assertEqual(p,[.3])
        self.assertRaises(ValueError,a.issue,1,.3,z)
        self.assertRaises(ValueError,a.settle,1,.8,False)
        a.settle(0,.8,False)
        q = a.issue(1,.3,z)
        self.assertEqual(len(q),5)
        self.assertGreater(q[0],.3)
        self.assertEqual(a.stats,ridge_stats())
        a.settle(1,.8,False)
        self.assertNotEqual(a.stats,ridge_stats())

    def test_anchor(self):
        a = Agent("I1",ridge_stats())
        a.issue(30,.4,[.1]*20)
        a.settle(30,.5,False)
        a.issue(31,.3,[.1]*20)
        b = deepcopy(a)
        a.settle(31,.1,True)
        b.settle(31,.9,True)
        self.assertEqual(a.__dict__,b.__dict__)
        self.assertEqual(len(a.issue(32,.3,[.1]*20)),1)

    def test_budget(self):
        for branch in VARIANTS:
            a = Agent(branch,ridge_stats())
            for j in range(TRIALS):
                a.issue(j,.4,[.1*(-1)**j]*20)
                a.settle(j,.5,j%32==31)
            counts = a.finish()
            active = int(branch!="frozen")
            self.assertEqual(counts["writes"],152*active)
            self.assertEqual(counts["probe_reads"],604*active)
            self.assertEqual(counts["probe_scores"],588*active)
            self.assertEqual(counts["discarded_at_anchor"],16*active)
            self.assertEqual(counts["unused_terminal"],4*active)

    def test_tape(self):
        mock = Tape.__new__(Tape)
        mock.count = 4032
        mock.step = 0
        self.assertRaises(ValueError,mock.consume,1)
        self.assertRaises(ValueError,mock.observe,1)

    def test_context(self):
        x = [.25]*10
        y = augment(x,[])
        self.assertEqual(y,[.25]*12)
        m = Context().observe(y,.25)
        self.assertEqual(len(m),8)
        self.assertEqual(direction(y,m),[0.]*12+m)

    def test_gate_all_leads(self):
        alltags = ["M"+str(i)+"."+name for i in range(2) for name in (*VARIANTS,"static")]
        from exchange import BASE
        scores = {k:{"full":[1.,1.,1.,1.],"first":[1.]*4} for k in [*alltags,*BASE]}
        mem = {k:dict(within_two_percent=True,within_original_two_percent=True) for k in alltags}
        for name in ("M0.I1","M1.I1"):
            scores[name]["full"] = [.99]*4
            scores[name]["first"] = [.99]*4
        self.assertTrue(gates(scores,mem)["qualifies"])
        scores["M0.I1"]["full"][1] = 1.
        self.assertFalse(gates(scores,mem)["qualifies"])


if __name__ == "__main__":
    unittest.main()
