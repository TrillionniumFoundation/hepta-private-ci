from fractions import Fraction as Q
from unittest import TestCase
from . import model as r


class Recovery(TestCase):
    def check_duration(self,virtual,extra):
        hit=([r.ONE],[r.ONE])
        if extra:
            checks=[(r.ZERO,r.ONE,r.ONE)]
        else:
            checks=[(r.ONE,r.ZERO,r.ZERO)]
        start=r.arrivals(hit,checks)
        stay=[[min(n,virtual)*r.G]*2 for n in range(64)]
        v=r.branches(start,stay,64)
        paid=3+extra
        self.assertEqual(v["bill"]["sent"],[min(64,paid+virtual)*r.G]*2)
        self.assertEqual(v["entry"][r.REJECTED],r.ZERO)
        again=paid+virtual<=32
        self.assertEqual(v["entry"][r.RETIRED],[r.G*again]*2)
        sub=r.branches(start,stay,32)
        for mode in r.MODES:
            choice=r.combine(v,sub["bill"],mode)
            repeat=again and mode==r.RETIRED
            self.assertEqual(choice["both"],[r.G*repeat]*2)
            count=min(64,paid+virtual)+repeat*min(32,paid+virtual)
            self.assertEqual(choice["sent"],[count*r.G]*2)

    def test_last_commitment(self):
        for extra in (False,True):
            for n in (1,27,28,29,30,61):
                self.check_duration(n,int(extra))

    def test_unopened(self):
        hit=([r.ONE],[r.ONE])
        start=r.arrivals(hit,[(r.ZERO,r.ONE,r.ZERO)])
        stay=[[n*r.G]*2 for n in range(64)]
        item=r.branches(start,stay,64)
        self.assertEqual(item["entry"],{mode:r.ONE for mode in r.MODES})
        self.assertEqual(item["bill"]["sent"],[3*r.G]*2)
        twice=r.combine(item,item["bill"],r.RETIRED)
        self.assertEqual(twice["sent"],[6*r.G]*2)
        self.assertEqual(twice["both"],r.ZERO)

    def test_conditional_union(self):
        x=[r.G//20]*2
        y=[r.G//40]*2
        for mode in r.MODES:
            z=r.risk(x,y,mode)
            self.assertEqual(z["any"],[59*r.G//800]*2)
            self.assertEqual(z["both_upper"],int(mode==r.RETIRED)*r.G//800)
            self.assertEqual(z["count_upper"],(59+int(mode==r.RETIRED))*r.G//800)
        self.assertEqual(r.union([0,1],[r.G-1,r.G]),[r.G-1,r.G])

    def test_roundup(self):
        test=lambda c,n:(Q(7*c,477),)*2
        for step in range(6):
            v=r.lifetime(test,step)
            self.assertLessEqual(v["sufficient"][1],8*r.G)
            self.assertGreater(v["neighbor"][0],8*r.G)
            self.assertEqual(v["cap"],int((7-Q(8*step,100))*477/7))
