from fractions import Fraction as Q
from functools import lru_cache
from unittest import TestCase

from . import curve as a

np,l = a.np,a.l


class Accuracy(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library = a.library()
        cls.fn,_ = cls.library.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.library.__exit__(None,None,None)

    def test_expectation(self):
        masks = [0,24,95]
        laws = a.frequencies()[masks]
        cuts = np.array([0,0,301,198,40,25,99],dtype=np.int32)
        for rate in l.x.RATES:
            compiled = a.curves(self.fn,rate,cuts,laws)
            w = l.steps(rate).tolist()
            for i,row in enumerate(laws.tolist()):
                @lru_cache(None)
                def exact(n,d):
                    if not n:
                        return Q(0)
                    after = [n if d-s<=cuts[n] else exact(n-1,d-s) for s in w]
                    return sum(Q(v,l.MASS)*y for v,y in zip(row,after,strict=True))
                for d in (0,8,169,322,633,799,1024,4777):
                    scaled = exact(6,d)*a.VALUES
                    self.assertTrue(int(compiled[i,d])<=scaled<=int(compiled[i,d])+6)

    def test_guards(self):
        law = a.frequencies()
        law[0,0] += 1
        cuts = np.array([0,0,101],dtype=np.int32)
        self.assertRaises(ArithmeticError,a.curves,self.fn,244,cuts,law)
        self.assertRaises(ArithmeticError,a.curves,self.fn,244,cuts,law[:,:4])

    def test_compression(self):
        m = np.array([[10,10],[8,9],[3,6],[2,4],[0,0]],dtype=np.uint64)
        limits = np.array([0,5,7,8,5,0],dtype=np.uint64)
        raw,distinct,idx = a.remap(m,limits)
        self.assertEqual(raw.tolist(),[4,3,2,2,3,4])
        self.assertTrue((raw==distinct[idx]).all())
        rows = np.zeros((a.COUNT,4),dtype=np.uint32)
        rows[:,2] = 7
        data = a.shrink(rows,distinct)
        self.assertEqual(data[idx][:,1].tolist(),[0,0,7,7,0,0])
