"""Offline arithmetic and evidence checks. Does not train or generate the trajectories."""
import sys,json,unittest
from copy import deepcopy
from fractions import Fraction as F
from pathlib import Path
from math import factorial
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root))
import cert183 as c
import verify as v
class Test(unittest.TestCase):
    def inside(self,i,x):
        self.assertLessEqual(i[0],x*c.Q)
        self.assertLessEqual(x*c.Q,i[1])
    def test_signed(self):
        for a in range(-14,15):
            x=F(a,7)
            for b in range(-12,13):
                y=F(b,3)
                t=c.rat(a,7)
                u=c.rat(b,3)
                self.inside(c.mul(t,u),x*y)
                self.inside(c.add(t,u),x+y)
                self.inside(c.sub(t,u),x-y)
                if b>0:self.inside(c.div(t,u),x/y)
    def test_exp_rational(self):
        for k in range(17):
            x=F(k,4)
            m=sum(x**j/factorial(j) for j in range(150))
            n=m+2*x**150/factorial(150)
            for sign in [1,-1]:
                i=c.exp(c.rat(sign*k,4))
                for end in (m,n):self.inside(i,end**sign)
    def test_log_rational(self):
        for k in range(5,20):
            z=F(k,4)
            x=(z-1)/(z+1)
            lo=2*sum(x**j/j for j in range(1,601,2))
            hi=lo+4*x**601/601
            b=c.logz(c.rat(k,4))
            self.inside(b,lo)
            self.inside(b,hi)
    def test_ties(self):
        for n in range(-151,152):self.assertEqual(c.even(n,2),round(F(n,2)))
    def test_uncertain(self):
        with self.assertRaises(ValueError):c.nearest((0,c.Q),1,'unknown')
        with self.assertRaises(ValueError):c.nearest(c.rat(-1,2),1,'tie')
    def test_domain(self):
        for fn,val in [(c.exp,c.rat(5)),(c.recip,c.zero),(c.logz,c.one)]:
            with self.assertRaises(ValueError):fn(val)
    def test_portability(self):
        self.assertEqual(v.verify(),json.loads((root/'result.json').read_text()))
    def test_required_slack(self):
        a=json.loads((root/'rog.json').read_bytes())
        for name in a['stats']:
            for key in ('min_twice_slack','count'):
                b=deepcopy(a)
                b['stats'][name][key]=0
                with self.assertRaises(ValueError):v.checked(b)
    def test_trace(self):
        a=json.loads((root/'desktop.json').read_bytes())
        a['traces'][0]['states'][0]+=1
        with self.assertRaises(ValueError):v.checked(a)
if __name__=='__main__':unittest.main()
