from decimal import Decimal as D, localcontext
from fractions import Fraction as F
import json
from pathlib import Path
import unittest

import numpy as np
import drift as w


def brute(n,x,scan):
    factors,prices = w.constants()
    hurdle = prices[7680 if scan else 60]
    for stop in range(1,w.T+1):
        for start in range(stop) if scan else (0,):
            k = int(sum(x[start:stop]))
            m = int(sum(n[start:stop]))-k
            if any(k*a+m*b>=hurdle for a,b in factors):
                return stop
    return w.T+1


class Delay(unittest.TestCase):
    def test_round(self):
        with localcontext() as ctx:
            ctx.prec = 80
            def log(x):
                return (D(x.numerator)/D(x.denominator)).ln()*w.UNIT
            pairs,limits = w.constants()
            for q,(a,b) in zip(w.TARGETS,pairs):
                self.assertTrue(a<=log(q/w.B)<a+1)
                self.assertTrue(b<=log((1-q)/(1-w.B))<b+1)
            for k,v in limits.items():
                self.assertTrue(v-1<log(F(k))<=v)

    def test_scan(self):
        _,mass,_,_ = w.pricing()
        n,x = w.sample(300,mass,w.P,112,F(21,25))
        for scan in (False,True):
            times = w.alarms(n,x,scan)
            for i in range(4):
                t = brute(n[i],x[i],scan)
                self.assertEqual(times[i],t)
                if t<w.T:
                    v = x[i:i+1].copy()
                    v[:,t:] = n[i:i+1,t:]-v[:,t:]
                    self.assertEqual(w.alarms(n[i:i+1],v,scan)[0],t)
        with self.assertRaises(ValueError):
            w.alarms(n,n+1,True)

    def test_envelope(self):
        read,mass,g,s = w.pricing()
        self.assertAlmostEqual(float(g),w.fit.value(3624)["at_input"])
        self.assertAlmostEqual(float(g+s*(w.P-w.B)),w.fit.value(3624)["reference"])
        self.assertLess(read-mass*F(3,5),F(1,20))
        for q in w.TARGETS:
            b = w.detectability(q,mass)
            # Independent rational enclosures for both sides of the information inequality.
            def log(x):
                a,z = w.c.log_bounds(x.numerator)
                u,v = w.c.log_bounds(x.denominator)
                return a-v,z-u
            yes = log(q/w.B)
            no = log((1-q)/(1-w.B))
            one = [mass*(q*a+(1-q)*z) for a,z in zip(yes,no)]
            need = [F(9,10)*x for x in log(F(19))]
            size = b["min_requests"]
            self.assertLess((size-1)*one[1],need[0])
            self.assertGreaterEqual(size*one[0],need[1])

    def test_summary(self):
        r = json.loads(Path(__file__).with_name("drift.json").read_bytes())
        self.assertEqual(len(r["simulation"]),11)
        for row in r["simulation"]:
            for variant in ("first","scan"):
                a,b = row["comparison"][variant]
                self.assertEqual(a["no_alarm"],b["no_alarm"])
                self.assertGreaterEqual(a["effective"],b["effective"])
                self.assertLessEqual(b["active_batches"]-a["active_batches"],3*r["runs"])
                self.assertGreaterEqual(b["post_requests"],a["post_requests"])
        c = r["simulation"][9]["comparison"]
        self.assertGreater(c["scan"][0]["net"],0)
        self.assertLess(c["scan"][1]["net"],0)
