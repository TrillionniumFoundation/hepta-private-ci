from fractions import Fraction as Q
import math
from pathlib import Path
import tempfile
import unittest

from nine_iut import ARMS, Panel, Data
import nine_single as v
from test_nine_iut import lottery, certain


class Single(unittest.TestCase):
    def test_log(self):
        for k in range(-1250,1251):
            p = v.fourth([k**j for j in range(1,5)],1250)
            self.assertLessEqual(float(p),math.log1p(.4*k/1250)+2e-16)
        self.assertLess(math.exp(-5)+math.exp(-7),.01)

    def test_pair(self):
        for key in v.new():
            s = v.SinglePanel(key)
            duplicate = Panel(key)
            raw = []
            for j in range(4):
                r = [v.Sample(split,{name:lottery(split,(j+a)%3,j)
                                     for a,name in enumerate(v.ACTORS)}) for split in s.splits]
                s.add(r)
                cases = []
                for d in s.splits:
                    p,q = lottery(d,j%3,j),lottery(d,(j+1)%3,j)
                    cases.append(Data(d,dict(zip(ARMS,(p,q,q),strict=True))))
                duplicate.add(cases)
                raw.append(r)
            self.assertEqual(duplicate.empirical.report(),s.empirical.report())
            for i,name in enumerate(("mean","calls")):
                sums = [sum(v.floor(v.K*getattr(row,name)) for row in pair) for pair in raw]
                self.assertEqual(s.powers[i],[sum(x**k for x in sums) for k in range(1,5)])
            for k,a,b in s.mom.items():
                values = []
                for pair in raw:
                    z = 0
                    for d in pair:
                        x = sum(max(0,t-k)*m for t,m in d.positive.items())
                        y = sum(max(0,t-s.eta)*m for t,m in d.negative.items())
                        cost = min(y,max(0,v.LIMIT[d.split]-s.eta)*v.K)
                        z += (k-s.eta)*v.K - (v.K>>19) + 20*(x-cost)
                    self.assertLessEqual(abs(z),s.bound(k))
                    values.append(z)
                self.assertEqual((a,b),(sum(values),sum(x*x for x in values)))

    def test_eligibility(self):
        states = v.new()
        with self.assertRaises(ValueError):
            v.result(states,v.N)
        for sign in (-1,0,1):
            r = v.new()
            for p in r.values():
                cases = [v.Sample(s,{v.ACTORS[0]:certain(Q(-3,2) if sign>0 else 0,5),
                                     v.ACTORS[1]:certain(min(sign,0),5-sign)}) for s in p.splits]
                for _ in range(2700):
                    p.add(cases)
            self.assertEqual(v.result(r,2700)["joint"],sign>0)

    def test_unsuitable_fixed_eta(self):
        # All three empirical gains strictly positive do not suffice. A high
        # candidate threshold can exceed the parent's entire support.
        p = v.SinglePanel(("iid","learned"))
        case = v.Sample("iid",{v.ACTORS[0]:certain(0,5),v.ACTORS[1]:certain(1,4)})
        for _ in range(300):
            p.add([case])
        d = p.summary()
        self.assertTrue(all(a>0 for a,b in d["empirical"]))
        self.assertFalse(d["above"][1])

    def test_no_second_acquisition(self):
        with tempfile.TemporaryDirectory() as d, self.assertRaises(FileExistsError):
            v.acquire(None,Path(d),"0"*40)

    def test_malformed(self):
        with self.assertRaises(ValueError):
            v.Sample("iid",{"e6":certain(0,1)})
        with self.assertRaises(ValueError):
            v.Sample("iid",{a:certain(-3,1) for a in v.ACTORS})
