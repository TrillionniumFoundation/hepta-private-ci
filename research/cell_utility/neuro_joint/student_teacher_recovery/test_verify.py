from unittest import TestCase
from . import verify as v


class Independent(TestCase):
    def test_deadline(self):
        for retried in (False,True):
            q=v.a.ONE
            flow=(v.ZERO,q,q) if retried else (q,v.ZERO,v.ZERO)
            for n in (32,64):
                for life in (1,28,29,45,65):
                    law=[[min(life,i)*v.G]*2 for i in range(64)]
                    bills,path=v.forecast([q],[q],law,[flow],n)
                    first=3+retried
                    self.assertEqual(path,[[int(first<=i<first+life)*v.G]*2 for i in range(n)])
                    self.assertEqual(bills["sent"],[min(first+life,n)*v.G]*2)

    def test_opposed(self):
        # 2.50% and 2.55%. Independent union 4.98625%, disjoint 5.05%.
        x,y=[v.G//40]*2,[v.G*255//10000]*2
        event=v.disjoint(x,y)
        self.assertEqual(event["any"][0]*10000,505*v.G)
        self.assertGreater(event["second_after_miss"][0],y[1])
        self.assertLess(x[0]+y[0]-x[0]*y[0]//v.G,v.G//20)

    def test_lag(self):
        law=[v.ZERO]*3+[v.a.ONE]*61
        result=v.guarantee(law,v.Q(1),v.Q(1))
        self.assertEqual(result["copy"][0],[v.G*61//64]*2)
