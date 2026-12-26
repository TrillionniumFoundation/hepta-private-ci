import json
import unittest
from collections import Counter
from fractions import Fraction as F

from .account import HERE, SCALE, GROUPS, PROB, crossover, curve, future
from .score import prices
from ..support import integrate, LEVELS


class Account(unittest.TestCase):
    def test_support(self):
        cells=Counter({-701:19,0:63,121:1,827:3,956:14})
        vec=curve(cells,45)
        ref=[sum((-4*x-20*max(0,x-u)-u)*n for x,n in cells.items())-32*45
             for u in range(1041)]
        self.assertEqual(vec,ref)
        row=prices({F(x,800):F(n,100) for x,n in cells.items()},F(145,100),0)
        self.assertEqual(row["gain"],F(max(vec),100*SCALE))

    def test_ties(self):
        self.assertIsNone(crossover([-20,-15],[0,-1],3))
        self.assertEqual(crossover([-20,-15],[6,5],3)["first_positive"],10)
        self.assertEqual(crossover([-20,-15],[6,6],2)["first_positive"],6)

    def test_ledger(self):
        x=json.loads((HERE/"account.json").read_bytes())
        h=json.loads((HERE/"history.json").read_bytes())
        for name,p in zip(GROUPS,PROB):
            g=x[name]
            arm=g["arm"]
            self.assertEqual(arm,h[name]["arms"]["primary"])
            pmf,extra,d=future(arm,p)
            b=curve(pmf,extra)
            if arm:
                q=p if arm>0 else 1-p
                self.assertEqual(F(max(b),SCALE*d),integrate(LEVELS[abs(arm)-1],q)["gain"])
            for mode in ("alternating","straight","reverse"):
                item=g[mode]
                freqs=Counter(dict(item["histogram"]))
                n=sum(freqs.values())
                self.assertEqual(n,h[name]["usage"]["tasks"])
                a=curve(freqs,g["additional_calls"])
                self.assertEqual(crossover(a,b,d),item["joint"])
                self.assertEqual(-sum(k*m for k,m in freqs.items()),item["reward_800"])
                losses={F(k,800):F(m,n) for k,m in freqs.items()}
                score=prices(losses,1+F(g["additional_calls"],n),0)
                self.assertEqual(score["gain"],F(max(a),n*SCALE))
                self.assertEqual(max(a),item["history_total_3200"])
                self.assertEqual(a[0],item["at_zero_3200"])
