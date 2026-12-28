from math import cosh,acosh
from pathlib import Path
import unittest
import numpy as np

from rival_sync import MODES,budget,degree,dispatch
from rival_sync_peers import order
from rival_sync_report import evaluate,read


class Schedules(unittest.TestCase):
    def solve(self,matrix,b,lo):
        for mode in MODES:
            calls=[0,0,0]
            def mv(x):
                calls[0]+=1
                return matrix@x
            def aggregate(*z,maximum=False):
                calls[1]+=1
                calls[2]+=len(z)
                self.assertEqual(maximum,mode=="chebyshev" and calls[1]==1)
                return z
            hi=max(np.sum(abs(matrix),axis=1))
            x,k,norm=dispatch(mode,b,mv,aggregate,lo,hi)
            self.assertEqual(tuple(calls),budget(mode,k))
            self.assertLess(norm,2.e-11)
            np.testing.assert_allclose(x,np.linalg.solve(matrix,b),rtol=1e-10,atol=2e-11)

    def test_identity_and_zero(self):
        self.solve(np.eye(5),np.zeros(5),1.)
        self.solve(2.*np.eye(7),np.arange(7,dtype=float),2.)

    def test_random(self):
        g=np.random.default_rng(528143)
        for n in (1,7,11,27):
            for ridge in (.0625,1.,16.):
                z=g.normal(size=(n,7))/4
                self.solve(z@z.T+ridge*np.eye(n),g.normal(size=n),ridge)

    def test_degree(self):
        for lo,hi in ((.0625,20.),(1.,16.),(1.,1.01)):
            sigma=(hi+lo)/(hi-lo)
            for norm in (1.,10.,100.):
                n=degree(lo,hi,norm)
                self.assertLessEqual(norm/cosh(n*acosh(sigma)),1.e-13)
                self.assertGreater(norm/cosh((n-1)*acosh(sigma)),1.e-13)

    def test_budget(self):
        f=lambda *v,**kw:v
        with self.assertRaises(ValueError):
            dispatch("chebyshev",np.ones(2),lambda z:z,f,1.e-7,2.)
        for k in ("cg","paired"):
            with self.assertRaises(ValueError):
                dispatch(k,np.ones(5),lambda z:-z,f,1.,2.)
        for z in ((0.,1.,1.),(1.,.25,5.),(1.,1.,float("nan"))):
            with self.assertRaises(ValueError):
                degree(*z)

    def test_interleaving(self):
        rows=np.array(order(9)[3:]).reshape(9,3)
        for v in range(3):
            self.assertEqual((rows==v).sum(0).tolist(),[3]*3)
        self.assertTrue(all(set(row)=={0,1,2} for row in rows))

    def test_receipt(self):
        path=Path(__file__).with_name("rival_sync_runs.jsonl")
        for name,val in (("steps",0),("safe",1),("global_rounds",33),("total",0),
                         ("time_ns",[3]*9),("distributed",float("nan"))):
            rows=read(path)
            self.assertTrue(evaluate(rows)["all_four"]["paired"]["reductions"])
            rows[0]["modes"]["paired"][name]=val
            with self.assertRaises(ValueError):
                evaluate(rows)


if __name__=="__main__":
    unittest.main()
