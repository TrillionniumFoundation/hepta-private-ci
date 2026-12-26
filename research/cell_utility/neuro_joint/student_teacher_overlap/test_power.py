from unittest import TestCase
from . import power as a


class IntegerPowers(TestCase):
    def test_powers(self):
        with a.compiled() as (fn,_):
            for j in (-3,-1,0,1,4):
                dist={j:a.Q(1,2),2:a.Q(1,4),-4:a.Q(1,4)}
                row=[0]*129
                row[64]=a.S
                for n in range(1,12):
                    fresh=[0]*len(row)
                    for i,x in enumerate(row):
                        for k,q in dist.items():
                            if 0<=i+k<len(row):
                                fresh[i+k]+=x*q
                    self.assertEqual(fresh,fn(dist,64,n))
                    row=fresh
            self.assertEqual(fn({0:a.Q(1)},1,1649),[0,a.S,0])
            self.assertEqual(fn({1:a.Q(1)},1,1649),[0,0,0])
