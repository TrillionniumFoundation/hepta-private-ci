from fractions import Fraction as F
from itertools import product
import json
from pathlib import Path
import unittest
import e6_service as e

HERE = Path(__file__).resolve().parent


def brute(ps):
    best = -100
    for actions in product((0,4,5),repeat=len(ps)):
        payoff = {1:F(),0:F(),-1:F()}
        for a,p in zip(actions,ps):
            if a==0:
                payoff[0] += F(1,len(ps))
            else:
                x = p if a==5 else 1-p
                payoff[1] += x/len(ps)
                payoff[-1] += (1-x)/len(ps)
        rem = F(1,20)
        loss = F()
        for r,m in sorted(payoff.items()):
            step = min(rem,m)
            rem -= step
            loss -= step*r
        j = payoff[1]-payoff[-1]-5*loss-F(1,100)
        best = max(j,best)
    return best


class Service(unittest.TestCase):
    def test_cutoff(self):
        for p in (F(1,7),F(6,7),F(1,2)):
            self.assertEqual(e.root(p,0),(F(),0))
        self.assertEqual(e.root(F(1,7)-F(1,1<<60),0)[1],4)
        self.assertEqual(e.root(F(6,7)+F(1,1<<60),0)[1],5)
        for t in (-1,0,1):
            self.assertEqual(e.root(F(1,2),t)[1],0)

    def test_pooled(self):
        for group in product([F(1),F(0),F(1,2),F(9,10),F(1,40)],repeat=3):
            reference = brute(group)
            candidates = []
            for t in (-1,0,1):
                origin = -5*max(0,-t)-F(t,4)-F(1,100)
                candidates.append(origin+sum(e.root(p,t)[0] for p in group)/3)
            self.assertEqual(max(candidates),reference)

    def test_report(self):
        d = json.loads((HERE/"e6_service.json").read_bytes())
        self.assertEqual(d["public_sha"],e.FRESH)
        self.assertEqual(d["counts"]["teacher_DPs"],1024)
        self.assertEqual(set(d["laws"]),set(e.LAWS))
        for law,s in d["laws"].items():
            for name in ("belief0","bank0"):
                self.assertEqual(s[name]["initial_actions"],{"0":128})
            self.assertAlmostEqual(max(s["informed"+str(t)]["fixed_support"]
                                       for t in (-1,0,1)),s["immediate_optimal_J"])
            self.assertGreater(s["full0"]["fixed_support"],-.01)
            self.assertLess(s["full0"]["coverage"],.15)
            self.assertEqual(s["immediate_optimal_J"]==-.01,law in ("own","neutral"))
            for name,part in s.items():
                if name!="immediate_optimal_J":
                    self.assertEqual(sum(part["initial_actions"].values()),128)
                    self.assertGreaterEqual(part["j"],part["fixed_support"])
