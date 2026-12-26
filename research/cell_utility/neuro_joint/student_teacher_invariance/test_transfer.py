from fractions import Fraction as Q
from unittest import TestCase
from . import transfer as t


class Union(TestCase):
    def test_price(self):
        g=t.prior.G
        self.assertEqual(t.ratio(Q(1,4),2*g),g//8)
        self.assertIsNone(t.ratio(Q(-1,4),g))

    def test_parts(self):
        self.assertEqual(t.regions([-1,0,1,2,0,1]),[[2,3],[5,5]])

    def test_cap(self):
        a,b=t.screen.NAMES
        previous=dict(proof=dict(lower={a:"-2",b:"-3"}))
        def value(x,y):
            return dict(results={a:dict(lower=x),b:dict(lower=y)})
        records=dict(budget=[value("-4","-1"),value("-1","-2")])
        self.assertEqual(t.cumulative(previous,records),[{a:-2,b:-3},{a:-2,b:-1},{a:-1,b:-1}])
