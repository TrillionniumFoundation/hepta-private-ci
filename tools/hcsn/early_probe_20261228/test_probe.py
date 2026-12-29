"""Only generated numeric input. Build the native HIA probe once."""
from decimal import Decimal as D,localcontext
import unittest
import numpy as np

from .probe import Probe,gather_pairs,rank,pack,BATCH
from .stress import uniform,near,boundaries


def independent(x,c):
    """High-precision, one scalar at a time. No vector approximation or fixed-point math."""
    with localcontext() as ctx:
        ctx.prec = 65
        distance = D(".825")-D(float(x))
        y = max(distance,D(0))
        z = (-y).exp()
        first = (1-z)**2*(D(469)/2474*(2+z)+D(2944)/11133*(3+2*z+z*z))
        second = D(640)/3711*(y*z**4-1+z)
        call = max(D(0),min(D(1),first+second))
        put = (1+3*y)*(-3*y).exp()
        hit = (D(".625")+y/2)*z*z if distance>=0 else 1-D(".375")*(2*distance).exp()
        t = D(".05")+D(".95")/(1+(-D(float(c))).exp())
        rate = D(".5")+hit
        steady = D(".5")/rate
        value = (3*call+9*put+4*steady*hit)/16
        decay = (-D(".75")*t).exp()
        diff = rate-D(".75")
        integ = t*decay if not diff else (decay-(-rate*t).exp())/diff
        next_b = decay/2+(1-decay)*value+D(".1875")*hit*integ*(D(".5")-steady)
        return float(6*(next_b-D(".375")))


class FirstStep(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.probe = Probe()

    def test_mapping(self):
        x = np.arange(900,dtype="<f4").reshape(2,450)
        z = gather_pairs(x)
        for i in range(77):
            r = 16*(i//4)+2*(i%4)
            np.testing.assert_array_equal(z[:,i],x[:,r:r+2])
        self.assertEqual(z[0,-1,1],305)

    def test_ties(self):
        a = np.zeros((3,77,2),dtype="<f4")
        c = np.zeros_like(a)
        r = self.probe.run(a,c)
        self.assertTrue((r["winner"]==0).all() and (r["runner"]==1).all())
        self.assertTrue((r["margin"]==0).all() and r["critical"].all())
        a[:,(11,33,66)] = [1.,-1.]
        r = self.probe.run(a,c)
        self.assertTrue((r["winner"]==11).all() and (r["runner"]==33).all())

    def test_clock(self):
        x = np.full((1,77,2),.625,dtype="<f4")
        t = np.zeros_like(x)
        t[0,75,:] = (-4.,3.)
        r = self.probe.run(x,t)
        self.assertNotEqual(r["scores"][0,75],0.)
        swapped = self.probe.run(x,t[:,:,::-1])
        self.assertEqual(r["scores"][0,75],-swapped["scores"][0,75])

    def test_decimal(self):
        for aa,bb in (boundaries(),uniform(12)):
            out = self.probe.run(aa,bb)
            for i in range(len(aa)):
                exact = [independent(aa[i,0,j],bb[i,0,j]) for j in (0,1)]
                self.assertLess(abs(exact[0]-exact[1]-out["f64_scores"][i,0]),4.e-15)
                self.assertLess(abs(exact[0]-exact[1]-out["scores"][i,0]),5.e-7)

    def test_chunks(self):
        a,b = uniform(BATCH+1)
        all_rows = self.probe.run(a,b)
        last = self.probe.run(a[-1:],b[-1:])
        np.testing.assert_array_equal(all_rows["score_words"][-1],last["score_words"][0])
        self.assertEqual(all_rows["summary"]["integer_words"],(BATCH+1)*234)

    def test_critical(self):
        a,b = near(80)
        v = self.probe.run(a,b)
        self.assertTrue(v["critical"].all() and v["winner_disagreement"].any())
        rank0,rank1,margin = rank(v["scores"])
        for k,x in zip(("winner","runner","margin"),(rank0,rank1,margin),strict=True):
            np.testing.assert_array_equal(x,v[k])

    def test_domains(self):
        a,b = uniform(2)
        for x,y in ((a.astype(float),b),(a[:0],b[:0]),(a[:,:76],b[:,:76]),(a,b[:1])):
            with self.assertRaises(ValueError):
                self.probe.run(x,y)
        for value in (np.nan,np.inf,-np.inf,2.01,-2.01):
            x = a.copy()
            x[0,0,0] = value
            with self.assertRaises(ValueError):
                self.probe.run(x,b)
        b[0,0,0] = -6.1
        with self.assertRaises(ValueError):
            self.probe.run(a,b)
        with self.assertRaises(ValueError):
            gather_pairs(np.zeros((1,305),"<f4"))

    def test_native_range_and_length(self):
        a,b = uniform(1)
        x = pack(a,b)
        y = np.zeros((1,234),"<i8")
        def rc(n,m):
            return self.probe.fn(x.ctypes.data,n,y.ctypes.data,m)
        self.assertEqual(rc(x.nbytes,y.nbytes),0)
        self.assertNotEqual(rc(x.nbytes-8,y.nbytes),0)
        self.assertNotEqual(rc(x.nbytes,y.nbytes-8),0)
        for j,raw in enumerate((0x40000001,0xc0c00001,0x7fc00000,0x1_0000_0000)):
            old = x.ravel()[j]
            x.ravel()[j] = raw
            self.assertNotEqual(rc(x.nbytes,y.nbytes),0)
            x.ravel()[j] = old


if __name__=="__main__":
    unittest.main()
