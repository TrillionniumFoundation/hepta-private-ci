import math
import unittest
from fractions import Fraction as F
from .evidence import CAP,LOCAL,UNIT,Q,FRAME,TASKS,decode,report,step,wire,decisions
from .future import mix


class Gate(unittest.TestCase):
    def test_conditional_bound(self):
        for f in (0.,2**-65,.001,.2,.5,.9,1-2**-50,1.):
            for p in (F(f),F(math.ceil(F(f)*2**53),2**53)):
                for x in (0.,.03,.5,.94,1.):
                    a,b=[report(x,f,i) for i in (0,1)]
                    self.assertEqual(a[0]+b[0],Q)
                    self.assertTrue(F(b[1],Q)>=p and F(a[1],Q)>=1-p)
                    for s in (0,UNIT,CAP,LOCAL):
                        self.assertLessEqual((1-p)*step(s,*a,LOCAL)+p*step(s,*b,LOCAL),s)

    def test_multiple(self):
        good=(Q//2,Q//4)
        for ratio in (2,3,4):
            repeated=wire([(ratio,1)]*TASKS)
            hits=decisions(repeated)
            i=math.ceil(math.log(1000,ratio))
            self.assertEqual(hits["pooled"],i)
            self.assertEqual(hits["single"],8*(i-1)+1)
            self.assertEqual(hits["mean"],8*i)
            self.assertGreaterEqual(hits["adjusted"],hits["uncorrected"])
        raw=wire([good]*TASKS)
        self.assertEqual(len(raw),2560)
        self.assertEqual(decode(raw),[good]*TASKS)

    def test_relabeling(self):
        # One fair outcome declared as many different attempts triggers with probability 1/2.
        for y in (0,1):
            r=report(.99999,.5,y)
            self.assertEqual(bool(decisions(wire([r]*TASKS))["pooled"]),bool(y))

    def test_reject(self):
        raw=wire([(2,1)]*TASKS)
        j=FRAME.size
        for bad in (raw[:-j],raw+raw,raw[:j]+raw[:-j],raw[j:2*j]+raw[:j]+raw[2*j:],
                    FRAME.pack(0,0,0,1)+raw[j:],FRAME.pack(0,0,1,Q+1)+raw[j:]):
            with self.assertRaises(ValueError):
                decisions(bad)
        self.assertLess(LOCAL*Q,2**64)

    def test_mix_tail(self):
        def rec(x):
            return dict(payoff={F(x):F(1)},calls=F(1),completion=F(1))
        d=[dict(e6=rec(1),direct=rec(-1))]
        self.assertEqual(mix(d,F(1,40))["pooled_CVaR95"],0)
        self.assertEqual(mix(d,F(1,2))["pooled_CVaR95"],1)
