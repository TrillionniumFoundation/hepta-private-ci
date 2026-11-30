"""Independent exact rounding and manufactured cancellation/underflow controls."""
from fractions import Fraction as F
import math
import random
import sys
import unittest
from affine_envelope import build, outward, intersect, ETA


def rn(value):
    value = float(value)
    if not math.isfinite(value):
        raise ArithmeticError("manufactured reference overflow")
    return value


def reference49(h, p, q, alpha):
    """Separate scalar implementation of the documented source tree."""
    t = F(alpha)
    words = list(p) if t == 0 else list(q) if t == 1 else [
        rn((1-t)*F(a)+t*F(b)) for a,b in zip(p,q)]
    products = [rn(F(x)*F(y)) for x,y in zip(h,words)]
    lanes = products[:8]
    for start in (8,16,24,32,40):
        for k in range(8):lanes[k]=rn(F(lanes[k])+F(products[start+k]))
    a=rn(F(lanes[0])+F(lanes[1]));b=rn(F(lanes[2])+F(lanes[3]))
    c=rn(F(lanes[4])+F(lanes[5]));d=rn(F(lanes[6])+F(lanes[7]))
    total=rn(F(rn(F(a)+F(b)))+F(rn(F(c)+F(d))))
    total=rn(F(total)+F(products[48]))
    return rn(F(0)+F(total))


class Controls(unittest.TestCase):
    def assert_encloses(self,e,h,p,q,alpha,lo=0.,hi=1.):
        lower,upper=e.interval_exact(lo,hi)
        actual=F(reference49(h,p,q,alpha))
        self.assertLessEqual(lower,actual);self.assertLessEqual(actual,upper)
        wl,wu=e.interval_words(lo,hi)
        self.assertLessEqual(F(wl),lower);self.assertLessEqual(upper,F(wu))

    def test_nonmonotone_cancellation_source_example(self):
        h=[0.]*49;h[0]=h[1]=h[48]=1.
        p=[0.]*49;q=p.copy();p[0]=1.;q[0]=1.25;q[1]=-.25
        e=build(h,p,q)
        points=[0.,3*2.**-53,5*2.**-53]
        self.assertEqual([reference49(h,p,q,t) for t in points],[1.,1.-2.**-53,1.])
        self.assertEqual(e.intercept,1);self.assertEqual(e.slope,0)
        for t in points:self.assert_encloses(e,h,p,q,t)
        low,high=e.interval_words(0.,1.)
        self.assertLess(high-low,1e-13)
        self.assertGreater(.5/(high-low),1e12)

    def test_independent_random_words_and_subintervals(self):
        rng=random.Random(170119)
        points=[0.,float.fromhex('0x0.0000000000001p-1022'),2.**-53,.125,.5,
                math.nextafter(.5,1.),.875,math.nextafter(1.,0.),1.]
        for _ in range(8):
            h=[rng.uniform(-1,1) for _ in range(48)]+[1.]
            p=[math.ldexp(rng.uniform(-1,1),rng.randrange(-30,31)) for _ in range(49)]
            q=[math.ldexp(rng.uniform(-1,1),rng.randrange(-30,31)) for _ in range(49)]
            e=build(h,p,q)
            for t in points:
                self.assert_encloses(e,h,p,q,t)
                self.assert_encloses(e,h,p,q,t,t,t)

    def test_subnormal_interpolation_and_product(self):
        eta=float(ETA);h=[0.]*49;h[0]=.5;h[48]=1.
        p=[0.]*49;q=p.copy();q[0]=3*eta
        e=build(h,p,q)
        for t in (0.,.25,.5,.75,1.):self.assert_encloses(e,h,p,q,t)
        self.assertGreater(e.error,0)

    def test_known_exact_affine_coefficients(self):
        h=[0.]*49;h[0]=.5;h[1]=-.25;h[48]=1.
        p=[0.]*49;q=p.copy();p[0]=.5;p[1]=1.;p[48]=.25
        q[0]=1.;q[1]=-1.;q[48]=.5
        e=build(h,p,q)
        self.assertEqual(e.intercept,F(1,4));self.assertEqual(e.slope,1)
        self.assertEqual(e.absolute_product_bound,F(5,4))
        for t in (0.,.25,.5,.75,1.):self.assert_encloses(e,h,p,q,t)

    def test_outward_conversion_near_midpoint_and_zero(self):
        for x in (F(1)+F(1,1<<53),-F(1)-F(1,1<<53),ETA/2,-ETA/2,F(0)):
            self.assertLessEqual(F(outward(x,True)),x)
            self.assertLessEqual(x,F(outward(x,False)))

    def test_overflow_and_invalid_domain_refuse(self):
        h=[1.]*49;p=[sys.float_info.max]*49
        with self.assertRaises(ArithmeticError):build(h,p,p)
        with self.assertRaises(ValueError):build([0.]*49,[0.]*49,[0.]*49)
        h=[0.]*48+[1.];p=[0.]*49;e=build(h,p,p)
        with self.assertRaises(ValueError):e.interval_exact(-.1,1.)
        with self.assertRaises(ValueError):e.interval_exact(.5,.25)
        with self.assertRaises(ValueError):build(h,[float('nan')]+p[1:],p)

    def test_intersection_preserves_or_refuses(self):
        self.assertEqual(intersect((.75,1.25),(.9,1.1)),(.9,1.1))
        with self.assertRaises(ArithmeticError):intersect((0.,1.),(2.,3.))


if __name__=='__main__':unittest.main(verbosity=2)
