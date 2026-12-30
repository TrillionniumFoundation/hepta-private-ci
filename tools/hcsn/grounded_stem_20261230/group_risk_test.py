import itertools
import json
import math
import unittest

import numpy as np
from scipy.stats import binom
import group_risk as g


class Risk(unittest.TestCase):
    def test_direct_enumeration(self):
        rng = np.random.default_rng(952)
        y = rng.integers(0,10,40)
        x = rng.integers(-1,10,40)
        a = rng.integers(-1,10,(11,10))
        v = np.zeros((10,11),int)
        np.add.at(v,(y,x),1)
        z,n,cap = g.blocks(v,a)
        reference = np.zeros((len(a),3),int)
        for i,row in enumerate(a):
            for truth,p in enumerate(row):
                if p < 0:
                    continue
                for label,claim in zip(y,x,strict=True):
                    if p == claim:
                        reference[i,2 if truth != label else int(claim != label)] += 1
        np.testing.assert_array_equal(z,reference)
        self.assertEqual(n,40)
        self.assertLessEqual(int(z.sum(1).max()),cap)

    def test_minimum(self):
        self.assertEqual(g.needed(.01),299)
        for alpha in (g.ALPHA,g.ADJUSTED):
            for target in (.01,.001,.0001):
                n = g.needed(target,alpha)
                self.assertLessEqual(g.zero_upper(n,alpha),target)
                self.assertGreater(g.zero_upper(n-1,alpha),target)
        self.assertIsNone(g.zero_upper(0))
        self.assertIsNone(g.ratio_upper(0,0,60,0,.05))

    def test_exact_tail(self):
        for n in (1,7,26,60):
            for p in (.01,.09,.17,.5,.9):
                x = np.arange(n+1)
                probs = binom.pmf(x,n,p)
                for alpha in (g.ALPHA,g.ADJUSTED):
                    bad_upper = [g.cp_upper(k,n,alpha) < p-1e-13 for k in x]
                    bad_lower = [g.cp_lower(k,n,alpha) > p+1e-13 for k in x]
                    self.assertLessEqual(probs[bad_upper].sum(),alpha+1e-12)
                    self.assertLessEqual(probs[bad_lower].sum(),alpha+1e-12)

    def test_weighted_ratio_bound(self):
        # Exact finite mixture enumeration: either no action, one safe action,
        # or a block with three issued actions and two mistakes.
        for probs in ((.05,.94,.01),(.05,.45,.5),(.3,.5,.2),(.7,.05,.25)):
            truth = 2*probs[2]/(probs[1]+3*probs[2])
            for n in (4,10,28):
                fail = 0.
                for safe in range(n+1):
                    for bad in range(n+1-safe):
                        null = n-safe-bad
                        chance = (math.comb(n,safe)*math.comb(n-safe,bad)*
                                  probs[0]**null*probs[1]**safe*probs[2]**bad)
                        u = g.ratio_upper(2*bad,safe+3*bad,n,3,.05)
                        if u is not None and u < truth - 1e-13:
                            fail += chance
                self.assertLessEqual(fail,.05+1e-10)
        self.assertAlmostEqual(g.ratio_upper(0,60,60,1,.05),g.zero_upper(60))

    def test_effective_n_extremes(self):
        # Two iid Bernoulli attributes per independent row/column, 2 x 3 panel.
        p = np.array(list(itertools.product((0.,1.), repeat=5)))
        v,a = p[:,:2,None],p[:,None,2:]
        for matrix,neff in ((v+0*a,2),(0*v+a,3),((v+a)%2,6)):
            mean = matrix.mean((1,2))
            self.assertAlmostEqual(matrix[:,0,0].var()/mean.var(),neff)

    def test_no_action(self):
        z = np.zeros((60,3),int)
        row = g.full(z,5,0)
        self.assertEqual(row["coverage"],0)
        self.assertIsNone(row["bad_given_issued"])
        self.assertIsNone(row["simultaneous"]["active_bad_upper"])
        self.assertIsNone(row["simultaneous"]["release_risk_upper"])

    def test_published(self):
        d=json.loads((g.HERE/"group_risk_results.json").read_bytes())
        self.assertEqual(d["pins"],g.PINS)
        self.assertEqual(d["new_speaker_groups"],0)
        for t,records in d["transitions"].items():
            x,y=t.split("_to_")
            for k,counts in records.items():
                m=np.array(counts)
                self.assertEqual(m.sum(),60)
                self.assertEqual(m[2].sum(),d["panels"][x][k]["bad_groups"])
                self.assertEqual(m[:,2].sum(),d["panels"][y][k]["bad_groups"])
        for t,case in d["panels"].items():
            for name,q in case.items():
                self.assertEqual(q["same"]*9,q["conflicts"])
                self.assertEqual(q["issued"],q["same_wrong"]+q["correct"]+q["false_release"])
                self.assertEqual(q["same"],q["correct"]+q["same_wrong"]+q["rejected_same"])
                self.assertGreaterEqual(q["active_groups"],q["bad_groups"])
                self.assertGreaterEqual(q["active_groups"],q["same_active_groups"])
                self.assertLessEqual(q["pointwise"]["coverage_lower"],q["coverage"]+1e-14)
                if q["issued"]:
                    self.assertGreaterEqual(q["simultaneous"]["release_risk_upper"],
                                            q["pointwise"]["release_risk_upper"]-1e-14)
            self.assertEqual(d["pareto"][t],g.pareto([case]))
        for a in d["fold_replay"]:
            for t,panel in a["panels"].items():
                for k in ("correct","false_release","same_wrong","active_groups","bad_groups"):
                    self.assertEqual(sum(z[k] for z in panel.values()),d["panels"][t][a["rule"]][k])


if __name__=="__main__":
    unittest.main()
