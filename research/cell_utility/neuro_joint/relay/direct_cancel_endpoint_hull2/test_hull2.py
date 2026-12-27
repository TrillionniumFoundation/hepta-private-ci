from unittest import TestCase
from .bounds import bill,enclose,verify,PRICES,UNIT,WEIGHT
from .search import propose
from .replay import errors


class Test(TestCase):
    def test_interior_optimum(self):
        # Two opposite target directions, loss a² versus (1−a)².
        left = [[UNIT,0],[0,0]]
        right = [[0,0],[0,UNIT]]
        frames = [(left,left),(right,right)]
        r = propose(frames)
        self.assertLessEqual(r["lower"],-UNIT//4)
        self.assertGreaterEqual(r["upper"],-UNIT//4)
        self.assertLess(r["upper"]-r["lower"],10**7)
        self.assertEqual(verify(frames,[WEIGHT//2]*2,[WEIGHT//2]*2)["upper"],-UNIT//4)

    def test_identical(self):
        for n in (1,2,4):
            zero = [[0]*n for j in range(n)]
            item = propose([(zero,zero)]*3)
            self.assertEqual((item["lower"],item["upper"]),(0,0))
            with self.assertRaises(ValueError):
                verify([(zero,zero)],[0]*n,[WEIGHT])

    def test_bills(self):
        row = dict(panels=2,increment=644*6,floor=[[UNIT]*4 for i in range(4)])
        for s,charge in [((0,),736),((1,),1288),((0,1),1656),((0,2),4600),
                         ((1,3),5152),((0,1,2,3),5520),((2,3),5520)]:
            self.assertEqual(bill(row,s),charge)
        lo,hi = enclose(row,(0,),(0,1),PRICES[1])
        self.assertEqual((lo,hi),([[0]],[[0]]))

    def test_aggregate_reversal(self):
        a = [[9,1,0],[4,6,0]]
        b = [[5,5,0],[5,5,0]]
        def risk(x):
            return [sum(k*k for k in e) for e in errors([[k/10 for k in row] for row in x],"refer")]
        self.assertLess(sum(risk(a)),sum(risk(b)))
        self.assertGreater(risk(a)[1],risk(b)[1])

    def test_enclosure_rounding(self):
        x,y = [[2,1],[1,2]],[[4,3],[3,4]]
        out = verify([(x,y)],[WEIGHT//2]*2,[WEIGHT])
        self.assertEqual(out["lower"],-4)
        self.assertEqual(out["upper"],1)
