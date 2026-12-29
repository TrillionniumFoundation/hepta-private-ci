from decimal import Decimal, localcontext
from fractions import Fraction
from random import Random
import unittest

import numpy as np

from mixture_plane import SCALE,log_floor,plane,proportional,reduce_rows


class IntegerSupport(unittest.TestCase):
    def test_logs(self):
        rng = Random(3701)
        with localcontext() as ctx:
            ctx.prec = 100
            for e in range(-1100,1101,25):
                for a,b in ((1,1),(2**53-1,2**52),(2**52+1,2**52),
                            (rng.randrange(1,1<<96),rng.randrange(1,1<<96))):
                    a <<= max(e,0)
                    b <<= max(-e,0)
                    truth = (Decimal(a)/Decimal(b)).ln()
                    low = Decimal(log_floor(a,b))/SCALE
                    self.assertLessEqual(low,truth)
                    self.assertLess(truth-low,Decimal("2e-11"))

    def test_exact_anchor(self):
        for x in ([.99,1.e-100,0.,.01],[0.,.4,.6],[5.e-324,.75,1.]):
            v = proportional(x)
            for t,p in zip(v,x,strict=True):
                self.assertEqual(Fraction(t,sum(v)),Fraction(p)/sum(map(Fraction,x)))

    def test_uniform(self):
        w = proportional([1/7]*7)
        x = np.full((17,7),.02)
        self.assertEqual(plane(x,w,True),[0]*7)
        self.assertEqual(plane(x,w,False),[0]*7)

    def test_joint(self):
        rng = np.random.default_rng(695)
        for _ in range(20):
            v = rng.dirichlet(np.ones(7)).tolist()
            a = rng.dirichlet(np.ones(3)).tolist()
            p = rng.uniform(.001,.4,size=(3,13,7))
            values = [plane(x,proportional(v),i==0) for i,x in enumerate(p)]
            coeff,bound = reduce_rows(values,proportional(a))
            self.assertEqual(min(coeff),bound)
            for x in rng.dirichlet(np.ones(7),size=50):
                ref = np.stack(((p[0,:,2]+p[0,:,3])*.5,p[1].mean(1),p[2].mean(1)))
                exact = np.log(ref/(p@x)).mean(axis=1)
                self.assertLessEqual(bound/SCALE,max(exact)+1.e-12)
                self.assertLessEqual(np.dot(coeff,x)/SCALE,np.dot(a,exact)+1.e-12)


if __name__=="__main__":
    unittest.main()
