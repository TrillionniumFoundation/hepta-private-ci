from fractions import Fraction as F
from unittest import TestCase
import numpy as np
from .certificate import Q,D,Verifier,direction,radius2
from .choose import line,fit


class Direction(TestCase):
    def test_duality(self):
        x = np.array([[2.,1.,0.],[1.,2.,0.],[0.,0.,1.]])
        b = np.array([0.,-.1,.2])
        result = fit(x,b,[0,1,2])
        for j in (4,32):
            report = result[j]
            self.assertTrue(all(hi>=lo-1.e-9 for lo,hi in zip(report["lower"],report["upper"])))
        self.assertTrue(np.all(np.array(result[4]["lower"])<=result[32]["lower"]))

    def test_line(self):
        rng = np.random.default_rng(32)
        u,v,b = rng.normal(size=(40,12)),rng.normal(size=(40,12)),rng.normal(size=40)
        t = line(u,v,b)
        value = np.linalg.norm(u+t[:,None]*v,axis=1)+b*t
        for a in np.linspace(0,1,100):
            self.assertTrue(np.all(value<=np.linalg.norm(u+a*v,axis=1)+b*a+1.e-12))
        self.assertAlmostEqual(line(np.array([[1.]]),np.array([[-2.]]),np.array([0.]))[0],.5)

    def test_fixed(self):
        rng = np.random.default_rng(12)
        gain = np.ones(D,np.float32)
        matrix = np.eye(D,dtype=np.float32)[:9]
        certify = Verifier(matrix,gain,gain)
        v = matrix[0]
        h,s = direction(v)
        self.assertEqual(s,F(127,128))
        self.assertEqual(radius2(v,0.),s)
        expected = (v.astype(float)-v.mean())/float(s)**.5
        self.assertLess(np.max(np.abs(h/Q-expected)),1/Q)
        w,m = certify.prove(v,0)
        self.assertTrue(m["qualified"])
        for _ in range(40):
            x = rng.normal(size=D)
            x *= 3.999/np.linalg.norm(x)
            z = x+8*w
            out = matrix@((z-z.mean())/np.sqrt(z.var()+1.e-5)+gain)
            self.assertGreaterEqual(out[0]-max(out[1:]),float(F(m["bound"])))
        self.assertFalse(certify.prove(-v,0)[1]["qualified"])
        with self.assertRaises(ValueError):
            direction(gain)
        with self.assertRaises(ValueError):
            Verifier(matrix*1.e6,gain,gain)
