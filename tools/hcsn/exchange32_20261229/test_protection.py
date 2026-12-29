"""No benchmark data. Validate the bound, aperture, round trip and rejection paths."""
from fractions import Fraction as F
from math import nextafter
import random
import unittest

from trial import clip
from protection import RISK, ROW, Risk, Shield, phi, radius, worst


class Tests(unittest.TestCase):
    def test_worst(self):
        for i in range(1,16):
            q = F(i,16)
            for m in range(-128,129):
                d = F(m,1024)
                if not 0<=q+d<=1:
                    continue
                choices = [F(0),F(1),min(F(1),max(F(0),q-50*d))]
                expected = max((q+d-y)**2-F(51,50)*(q-y)**2 for y in choices)
                self.assertAlmostEqual(worst(float(q),float(d)),float(expected),15)

    def test_inverse(self):
        for q in (1/16,.3,.5,.85,15/16):
            for side in (1.,-1.):
                k = q if side>0 else 1.-q
                b = RISK*(1+RISK)*k*k
                for budget in [0.,1e-25,1e-15,b,nextafter(b,0.),nextafter(b,1.),.25,1.]:
                    d = side*radius(q,side,budget)
                    self.assertAlmostEqual(worst(q,d),budget,14)

    def test_prefix(self):
        rng = random.Random(82)
        for reset in (True,False):
            risk = Risk(reset)
            deployed = ref = 0.
            for j in range(156):
                q,p = (rng.uniform(-1.,2.) for _ in range(2))
                w,_ = risk.propose(j,q,p,[q],[p])
                r = clip(w[0])
                risk.approve(r)
                # Adversary sees the action before choosing the label.
                y = min(1.,max(0.,clip(q)-(r-clip(q))/RISK))
                risk.settle(j,r,y)
                deployed += (r-y)**2
                ref += (clip(q)-y)**2
                self.assertLessEqual(deployed,1.02*ref+1e-12)
            self.assertEqual(risk.finish()["resets"],4 if reset else 0)

    def test_signed(self):
        risk = Risk()
        for j in range(2):
            w,log = risk.propose(j,.5,.7,[.5],[.7])
            if j==1:
                self.assertLess(log[0],0.)
                self.assertLess(w[0],.5)
            risk.approve(w[0])
            risk.settle(j,w[0],.2)

    def test_unsound(self):
        risk = Risk()
        risk.propose(0,.5,.7,[.5],[.7])
        with self.assertRaises(ValueError):
            risk.approve(.51)
        with self.assertRaises(ValueError):
            risk.propose(0,.5,.7,[.5],[.7])

    def rows(self):
        rng = random.Random(71)
        return [([rng.random() for _ in range(36)],[rng.random() for _ in range(20)],.75)
                for _ in range(19)]

    def test_restore(self):
        rows = self.rows()
        s = Shield(rows)
        payload = s.pack([1/36]*36,[-.1]*20)
        r = ROW.unpack(payload)
        self.assertLess(s.check(r),1e-12)
        for f,z,p in rows:
            self.assertAlmostEqual(s.read(r,f,z,s.features(f)),p,12)
        self.assertEqual(s.taper([0.]*16),1.)
        self.assertEqual(s.taper([100.]*16),0.)
        f = [0.]*20+[100.]*16
        n = ROW.unpack(s.pack([0.]*36,[1.]*20))
        self.assertEqual(s.read(n,f,[1.]*20,s.features(f)),.5)
        self.assertEqual(len(phi([0.]*16)),152)
        changed = list(r)
        changed[56] += .001
        with self.assertRaises(ValueError):
            s.check(changed)

    def test_rank(self):
        rows = self.rows()
        with self.assertRaises(ValueError):
            Shield([rows[0]]*19)


if __name__=="__main__":
    unittest.main()
