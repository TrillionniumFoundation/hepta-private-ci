from fractions import Fraction as Q
from functools import lru_cache
from itertools import product
from unittest import TestCase

from . import enclose as b

s,l,np = b.s,b.l,b.np


def exhaustive(raw,grid):
    options = []
    for v in raw:
        base = v*grid//s.U
        options.append((base,base+1))
    return min(max(d)-min(d)+grid for d in
               ([s.U*u-grid*v for u,v in zip(words,raw,strict=True)] for words in product(*options)))


class Offset(TestCase):
    def test_circle(self):
        for rate in b.x.RATES:
            raw = b.x.weights()[b.x.RATES.index(rate)].tolist()
            for g in (1,2,17,99,555,1024,7139):
                item = s.optimize(raw,g,g)
                self.assertEqual(item.spread,exhaustive(raw,g))
            expected = min(Q(s.N*exhaustive(raw,g)+s.U,2*s.U*g) for g in range(1,101))
            self.assertEqual(s.optimize(raw,1,100).gap(),expected)

    def test_projection(self):
        r = np.random.default_rng(711)
        line = r.integers(0,l.UP,size=s.N+1).tolist()
        line[0] = 0
        for rate in b.x.RATES:
            raw = b.x.weights()[b.x.RATES.index(rate)].tolist()
            for item in s.options(rate).values():
                fitted,shift = item.line(line)
                for t in (1,2,32,120,400,511):
                    j = s.N+1-t
                    for a,w in zip(raw,item.steps,strict=True):
                        value = Q(t*w+int(fitted[j])-shift,item.grid)
                        for bound in (a,a+1):
                            exact = Q(t*bound,s.U)+Q(line[j],s.GRID)
                            self.assertLessEqual(abs(value-exact),item.gap(t))

    def test_small(self):
        with b.library() as (fn,info):
            masks = l.boundary().tolist()
            for item in s.options(244).values():
                line = np.array([0,300,9,977,320,140],dtype=np.int32)
                data,_ = b.solve(fn,item.steps,line)
                @lru_cache(None)
                def prob(n,d):
                    if not n:
                        return Q(0)
                    after = [1 if d-w<=line[n] else prob(n-1,d-w) for w in item.steps]
                    return max(sum(Q(v,660)*a for v,a in zip(law,after,strict=True)) for law in masks)
                for h in (0,3,45,427,830,1011,len(data)-1):
                    self.assertTrue(int(data[h])-5<=prob(5,h)*l.RISK<=int(data[h]))

    def test_original(self):
        rates = s.options(244)
        self.assertEqual(rates[s.COARSE].steps,tuple(l.steps(244)))
        self.assertEqual(rates[s.SHIFT].grid,1024)
        self.assertLess(rates[s.SEARCH].gap(),Q(52,1000))
        self.assertLess(rates[s.FINE].gap(),Q(41,10000))
