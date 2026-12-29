"""Independent controls for c04_condition."""
from fractions import Fraction as F
import math
import unittest

import c04_condition as m


class Condition(unittest.TestCase):
    def test_recurrence(self):
        s0,s1 = F(2),F(1)
        for t in range(60):
            self.assertEqual(F(*m.exact_short(t)),s0)
            lo,hi = m.bounds(t)
            self.assertLessEqual(lo,m.K*s0)
            self.assertGreaterEqual(hi,m.K*s0)
            s0,s1 = s1,s1-m.PQ*s0

    def test_coarser_and_finer_enclosures(self):
        for k in (2**100,2**160,2**230):
            for threshold,offset,answer in ((2*m.TOL/m.D,0,1136759348),
                                             (F(1,32),1,465163207)):
                record = m.crossing(threshold,offset,k)
                self.assertEqual(record["first"],answer)
                self.assertGreater(record["before"][0],threshold*k)
                self.assertLess(record["after"][1],threshold*k)

    def test_direct_rational_gd(self):
        h,d = m.H,m.D
        a,b,c = F(0),F(0),F(0)
        for t in range(41):
            self.assertEqual(a,c)
            r,s = a+c,a+c+h*b-d
            self.assertEqual(abs(s),max(abs(r),abs(s)))
            self.assertEqual(-s,d*F(*m.exact_short(t))/2)
            self.assertEqual(h*b,d*(1-F(*m.exact_short(t+1))))
            a,b,c = (a-(r/2+s/(2+h*h))/2,b-h*s/(2*(2+h*h)),
                     c-(r/2+s/(2+h*h))/2)

    def test_binary64_short(self):
        h,d = float(m.H),float(m.D)
        rows = [(1.,0.,1.),(1.,h,1.)]
        w = [0.]*3
        for _ in range(4096):
            g = [0.]*3
            for row,y in zip(rows,[0.,d]):
                scale = math.sqrt(sum(a*a for a in row))
                v = [a/scale for a in row]
                e = sum(a*b for a,b in zip(v,w))-y/scale
                for j in range(3):
                    g[j] += e*v[j]
            w = [x-y/2 for x,y in zip(w,g)]
        residual = abs((w[0]+h*w[1])+(w[2]-h)-float(m.Y))
        self.assertLess(abs(residual-4.768226065102123e-7),1e-19)
        self.assertGreater(residual,float(m.TOL))

    def test_fail_closed(self):
        with self.assertRaises(ArithmeticError):
            m.compare(1,F(1),m.K)
        with self.assertRaises(ArithmeticError):
            m.eigenbounds(2**10)
        with self.assertRaises(ValueError):
            m.bounds(-1)
        with self.assertRaises(ValueError):
            m.crossing(F(2))
        with self.assertRaises(ValueError):
            m.crossing(F(1,4),2)

    def test_end_to_end(self):
        r = m.solve()
        self.assertLess(abs(r["raw_at_limit_approx"]-4.768226065102123e-7),1e-19)
        self.assertLess(r["word_gate_alone"]["first"],r["raw_gate"]["first"])
        self.assertFalse(r["late_floating_iteration_prediction"])


if __name__ == "__main__":
    unittest.main()
