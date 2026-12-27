import unittest
from fractions import Fraction as F
from hard_radius import *
class TestDistance(unittest.TestCase):
    def test_all(self):
        z=np.arange(65536,dtype=np.uint16)
        z=z[z&0x7f80!=0x7f80]
        np.testing.assert_array_equal(encode(decode(z)),z)
        m,h=parts(z)
        self.assertEqual(product((m,h),(m,h)),sum((int(a)<<int(b))**2 for a,b in zip(m,h)))
    def test_manual(self):
        rng=np.random.default_rng(3477)
        a,b=[encode(rng.normal(size=(20,40))) for _ in range(2)]
        s,c=squared(a,b)
        expected=sum(F(w)**2 for w in (decode(a)-decode(b)).ravel())
        self.assertEqual(F(s,1<<266),expected)
        d=rng.integers(0,2**32,size=4000,dtype=np.uint32).view('<f4')
        d=d[np.isfinite(d)]
        self.assertEqual(F(f32_squared(d),1<<298),sum(F(float(v))**2 for v in d))
    def test_ties(self):
        x=np.array([1.,1.+1/128])
        self.assertEqual(decode(encode(x+1/256)).tolist(),[1.,1.+2/128])
        self.assertEqual(decode(encode(-x-1/256)).tolist(),[-1.,-1.-2/128])
    def test_exhaust(self):
        rng=np.random.default_rng(3265)
        for seed in range(24):
            u=encode(rng.normal(size=30))
            d=rng.normal(size=30).astype('f4')*.04
            word,z=certify(u,d,1.,256)
            x=decode(u)
            exact=np.array([decode(encode(x+d.astype('d')*(i/256)))-x for i in range(z['ceiling']+1)])
            norms=(exact**2).sum(1)
            assert np.all(np.diff(norms)>=0)
            assert z['numerator']==np.nonzero(norms<=np.dot(x,x)/2500)[0][-1]
            np.testing.assert_array_equal(word,encode(x+exact[z['numerator']]))
if __name__=='__main__':unittest.main()
