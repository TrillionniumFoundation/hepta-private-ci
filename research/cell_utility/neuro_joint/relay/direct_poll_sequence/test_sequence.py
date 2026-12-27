from fractions import Fraction as F
from itertools import combinations,product
import unittest
from .schedule import risk,largest,search,variants


def brute(x,y,a,n):
    points = [(k,risk(x,y,n,k)) for k in range(n+1)]
    pure = [F(k) for k,cost in points if cost<=a]
    if not pure:
        return None
    mixed = pure.copy()
    for (i,u),(j,v) in combinations(points,2):
        if u<=a<=v:
            mixed.append(i+(j-i)*(a-u)/(v-u))
    return max(pure),max(mixed)-max(pure)


class Test(unittest.TestCase):
    def test_exhaustive(self):
        for n,r in product(range(1,10),range(1,20)):
            x,y,a = F(3,4),F(1,2),F(r,20)
            self.assertEqual(largest(x,y,a,n),brute(x,y,a,n))

    def test_strict(self):
        p = dict(win=1,bad=-1,strong=-1,price=1,threshold=F(1,2),low_cost=3,high_cost=4,
                 local_cost=2,cap=8,**{"pass":(F(4,5),F(1,2))})
        exact = search(p,F(2,5),False,0)
        mixed = search(p,F(2,5),True,0)
        self.assertEqual(exact["n"],3)
        self.assertEqual(mixed["n"],3)
        self.assertEqual(exact["previous"]["net"],0)
        self.assertGreater(mixed["shared"],exact["shared"])

    def test_coin(self):
        rows = variants(11,F(23,5))
        self.assertEqual([x["metadata"] for x in rows],[4,4])
        self.assertEqual(sum(v["prob"] for v in rows),1)
        self.assertEqual(sum(v["weak"]*v["prob"] for v in rows),F(23,5))

    def test_equal(self):
        self.assertEqual(largest(F(4,5),F(1,2),F(2,5),2),(1,F(0)))
        self.assertEqual(largest(F(4,5),F(1,2),F(4,5),1),(1,F(0)))
