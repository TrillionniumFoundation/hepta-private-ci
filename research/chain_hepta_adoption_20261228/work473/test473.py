"""Small independent algebra, interval and archive tests. Does not call any trainer or Rust binary."""
from decimal import Decimal,localcontext
from fractions import Fraction as F
from pathlib import Path
import runpy
import unittest
q=runpy.run_path(str(Path(__file__).with_name('verify473.py')))

class FiniteBounds(unittest.TestCase):
    def test_linear_no_risk(self):
        r=q['solve'](dict(parameters=[.5,.25,0,0,2,.125],counts=[0,1,3],values=[0,-2,-1],reward=-.125))
        self.assertEqual(r['mean'],F(-5,4))
        self.assertEqual(r['var'],F(3,16))
        self.assertLessEqual(abs(r['x']+F(7,6)),r['rad'])
        self.assertEqual(r['gradient'],[(0,0),(F(2,9),F(2,9)),(F(2,3),F(2,3))])
    def test_linear_risk_exact_energy(self):
        # delta=1/8, var=1, sqrt(1+var/delta)=3.
        r=q['solve'](dict(parameters=[.125,2,0,.5,2,0],counts=[1,1],values=[-2,0],reward=0))
        self.assertEqual(r['var'],1)
        self.assertLessEqual(abs(r['x']+F(9,10)),r['rad'])
        self.assertEqual(r['gradient'],[(F(7,15),F(7,15)),(F(1,3),F(1,3))])
    def test_integer_root_endpoints(self):
        for x in [F(0),F(1),F(9),F(11,3),F(1,10**80),F(3,7)]:
            a,b=q['sqrt_bounds'](x)
            self.assertLessEqual(a*a,x)
            self.assertGreaterEqual(b*b,x)
            self.assertLessEqual(b-a,F(1,q['S']))
    def test_transcendental_intervals(self):
        q['tail_proofs']()
        with localcontext()as c:
            c.prec=125
            for x in [F(0),F(-1,10**12),F(-1,2),F(-5,7),F(-1),F(-2)]:
                p=Decimal(x.numerator)/Decimal(x.denominator)
                a,b=p.exp(),(-p).exp()
                values=(F(((a+b)/2).ln()),F((a-b)/(a+b)))
                for v,(lo,hi) in zip(values,q['transcendental'](x)):
                    self.assertLessEqual(lo,v)
                    self.assertGreaterEqual(hi,v)
    def test_shifted_arity_and_source(self):
        d,qs,cs,rows,r=q['data']()
        self.assertEqual((len(qs),len(cs),len(rows),len(r)),(832,192,832,256))
        self.assertEqual(len(d['git_blobs']),13)
        self.assertEqual([i for c in cs for i in c['query_ids']],list(range(256,832)))
        self.assertEqual(sum(x[-1]for x in rows),61884)

if __name__=='__main__':
    unittest.main()
