from decimal import Decimal,localcontext
from functools import lru_cache
from fractions import Fraction as Q
from unittest import TestCase

from . import calibrate as c

np,l = c.np,c.l


class Shape(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library = c.library()
        cls.dll,_ = cls.library.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.library.__exit__(None,None,None)

    def test_exp(self):
        data = l.penalties()
        with localcontext() as ctx:
            ctx.prec = 60
            for i,entry in enumerate(data):
                exact = (Decimal(i-l.GRID)/l.GRID).exp()*l.VALUE
                self.assertEqual(int(exact),int(entry))

    def test_small(self):
        # Evaluate the true exponential surrogate at and beside every boundary,
        # with independent high precision, without a negative-state shortcut.
        with localcontext() as ctx:
            ctx.prec = 50
            for rate in l.x.RATES:
                profile = list(map(int,l.surrogate(rate)))
                increments = list(map(int,l.steps(rate)))
                self.assertEqual(sum(profile),l.MASS)
                @lru_cache(None)
                def values(r,d):
                    if not r:
                        return Decimal(0),Decimal(0)
                    stop = r-(Decimal(d)/l.GRID).exp()
                    wait = sum(v*max(values(r-1,d-s)) for v,s in zip(profile,increments,strict=True))/l.MASS
                    return stop,wait
                cutoff = c.shape(self.dll,rate,6)
                for r,edge in enumerate(map(int,cutoff[1:]),1):
                    for d in (-1,0,edge-1,edge,edge+1,edge+300):
                        a,b = values(r,d)
                        chosen = a if d<=edge else b
                        self.assertLessEqual(max(a,b)-chosen,Decimal(r+1)/l.VALUE)

    def test_adaptive_null(self):
        laws = tuple(tuple(map(int,row)) for row in l.boundary())
        self.assertEqual(set(map(sum,laws)),{l.DEN})
        for rate in l.x.RATES:
            increments = list(map(int,l.steps(rate)))
            for dynamic in (True,False):
                line = c.shape(self.dll,rate,5) if dynamic else np.zeros(6,dtype=np.int32)
                rows = c.intervals(self.dll,rate,line,3)
                @lru_cache(None)
                def tail(r,d):
                    if not r:
                        return Q(0)
                    future = [1 if d-w<=line[r] else tail(r-1,d-w) for w in increments]
                    return max(sum(Q(prob,l.DEN)*value for prob,value in zip(law,future,strict=True))
                               for law in laws)
                for r,row in zip((3,5),rows,strict=True):
                    choice = c.choose(row,Q(1,4))
                    for i in (0,1,10,173,579,choice.price-1,choice.price,len(row)-1):
                        exact = tail(r,i)
                        self.assertLessEqual(Q(int(row[i,0]),l.RISK),exact)
                        self.assertLessEqual(exact,Q(int(row[i,1]),l.RISK))
                    self.assertTrue(tail(r,choice.price)<=Q(1,4)<tail(r,choice.price-1))

    def test_guards(self):
        self.assertRaises(ArithmeticError,c.bound,(32,))
        self.assertRaises(ArithmeticError,c.bound,(5,0,3,0,25))
        self.assertGreater(c.bound((32,0,0,0,0)),c.BUDGET)
        self.assertLess(c.bound((0,0,0,0,32)),1/l.RISK)
        self.assertRaises(ArithmeticError,c.intervals,self.dll,244,np.asarray([0,-1],dtype=np.int32),1)
        self.assertRaises(ArithmeticError,c.shape,self.dll,244,512)
