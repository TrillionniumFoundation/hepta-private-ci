from fractions import Fraction as Q
from unittest import TestCase
from . import survival as s


def point(x):
    return [x*s.G]*2


def unit(j):
    r=[0]*(2*s.a.R+1)
    r[j+s.a.R]=s.S
    return s.r.margin.a.k.pack(r)


class Continued(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.context=s.compiled()
        cls.kernel,_=cls.context.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.context.__exit__(None,None,None)

    def test_deterministic_endpoint(self):
        for c in (1,27,28,29,30,61):
            item=dict(rows=[unit(-1),unit(-1)],error=0)
            for v in (0,s.G//3,s.G):
                series=s.horizon(self.kernel,item,c,[v,v],q=0)
                for n,(lo,hi) in enumerate(series):
                    known=min(c,n)*s.G+v*(c<=n-32)
                    self.assertLessEqual(lo,known)
                    self.assertLessEqual(known,hi)
                peak=min(c,60)*s.G+s.G+v*(c<=28)
                low,high=s.exposure(series)
                self.assertLessEqual(low,peak)
                self.assertGreaterEqual(high,peak)

    def test_support(self):
        item=dict(rows=[unit(-1),unit(1)],error=0)
        for p in (0,s.D//2,s.D):
            series=s.horizon(self.kernel,item,3,[1,s.G-1],q=p)
            for n,(lo,hi) in enumerate(series):
                self.assertLessEqual(lo,n*s.G)
                self.assertGreaterEqual(hi,n*s.G)
        for invalid in ([-1,0],[0,s.G+1],[2,1]):
            with self.assertRaises(ValueError):
                s.horizon(self.kernel,item,3,invalid)

    def test_time(self):
        for t in range(1,70):
            for credit in (Q(0),Q(1,3),Q(1)):
                values=[min(t,n)+credit*int(t<=n-32) for n in range(62)]
                self.assertTrue(all(0<=b-a<=1 for a,b in zip(values,values[1:])))
                self.assertLessEqual(values[61],1+values[60])

    def test_ambiguous(self):
        self.assertEqual(s.target(lambda c:point(8)),477)
        self.assertEqual(s.target(lambda c:point(8 if c<455 else 9)),454)
        self.assertIsNone(s.target(lambda c:[7*s.G,9*s.G] if c==455 else point(8 if c<455 else 9)))

    def test_equal_gate(self):
        a=s.a
        row=[0]*(2*a.R+1)
        row[a.R]=a.T//3
        row[-1]=a.T-row[a.R]
        weights=[row]*4
        tails=a.read(weights)
        rule=[a.WINDOW,25,-2,26]
        ordinary,_=a.full_precision(weights,tails,rule,s.Q0)
        self.assertEqual(s.second(weights,tails,rule,point(8),point(8)),ordinary)
