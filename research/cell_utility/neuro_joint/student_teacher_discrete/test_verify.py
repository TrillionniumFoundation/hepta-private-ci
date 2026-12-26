from itertools import product
from unittest import TestCase

from . import verify as v


class Audit(TestCase):
    def test_discrete(self):
        menu=[{k:(0,k*u*v.G) for k in range(4)} for u in (1,3,2,5)]
        gates={k:[k*v.G//4]*2 for k in range(4)}
        w=[i*v.G//20 for i in (1,2,1,2)]
        price=v.PRICE*100
        hi,rows=v.costs(menu,gates,w,price,0)
        for point in (0,2,9,12,16):
            target=point*v.G
            expected={}
            for perm in product(range(4),repeat=4):
                score=sum(menu[j][u][1] for j,u in enumerate(perm))
                risk=sum(w[j]*gates[u][0] for j,u in enumerate(perm))
                if risk<=v.BUDGET and score>=target:
                    expected[perm]=(risk,score)
            if hi<target*v.UNIT:
                self.assertFalse(expected)
            else:
                seen,_=v.alternatives(rows,price,hi-target*v.UNIT,target)
                self.assertEqual(seen,expected)
