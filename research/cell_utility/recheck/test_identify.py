from itertools import combinations
import unittest
from .identify import worlds,identify,VALID


class Identified(unittest.TestCase):
    def setUp(self):
        self.y = [x for x,n in VALID.items() for _ in range(n)]
        self.logs = [[(v,v==x) for v in (1,2,4)] for x in self.y]

    def test_structure(self):
        w,n = worlds(self.y)
        self.assertEqual((len(w),n),(24,4))
        self.assertEqual(identify(w,self.logs,7,"both")[0],self.y)
        self.assertEqual(identify(w,self.logs,0,"both")[0],[0]*16)
        self.assertEqual(identify(w,self.logs,1,"both")[1]["compatible"],6)

    def test_permute(self):
        for p in [list(reversed(range(16))),[(j*7)%16 for j in range(16)]]:
            w,_ = worlds([self.y[i] for i in p])
            v,_ = worlds(self.y)
            for m in range(8):
                pred,q = identify(v,self.logs,m,"both")
                z,r = identify(w,[self.logs[i] for i in p],m,"both")
                self.assertEqual((z,r),([pred[i] for i in p],q))

    def test_contradiction(self):
        w,_ = worlds([7]*16)
        self.assertEqual(w,[])
        z,r = identify(w,self.logs,7,"both")
        self.assertTrue(r["conflict"])
        self.assertEqual(sum(map(bool,z)),3)
        w,_ = worlds(self.y)
        self.logs[0][1] = (2,True)
        z,r = identify(w,self.logs,7,"both")
        self.assertTrue(r["conflict"])
        self.assertEqual(z[0],0)

    def test_three_misses(self):
        for no in combinations(VALID,3):
            for j in range(4):
                self.assertEqual({x>>j&1 for x in VALID if x not in no},{0,1})
