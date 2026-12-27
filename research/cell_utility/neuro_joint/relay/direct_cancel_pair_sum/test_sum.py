from itertools import product
from unittest import TestCase
from .schedule import JOINT,SEPARATE,UP,DOWN,check_plan,serialize,route,exchange,verify


class Test(TestCase):
    def test_budget(self):
        for plan,total,peak,phases in ((JOINT,18,5,7),(SEPARATE,22,8,8)):
            b = check_plan(plan)
            self.assertEqual(b["wire"],46*total)
            self.assertEqual(b["peak"],46*peak)
            self.assertEqual(b["phases"],phases)
            self.assertEqual(check_plan(serialize(plan))["counts"],b["counts"])
        self.assertEqual(max(check_plan(JOINT)["counts"]),(2*18+7)//8)
        for bad in (JOINT[:-1],(JOINT[0]*2,)+JOINT[1:],(JOINT[1],)+JOINT):
            with self.assertRaises(ValueError):
                check_plan(bad)

    def test_group(self):
        for m in (2,3):
            for x in product(range(m),repeat=8):
                for plan in (JOINT,SEPARATE):
                    prev,val = route(x,plan,lambda a,b:(a+b)%m,lambda a,i:a)
                    self.assertEqual(prev,list(x[-1:]+x[:-1]))
                    self.assertEqual(val,[sum(x)%m]*8)

    def test_sparse_exception(self):
        self.assertEqual(len(serialize(UP+DOWN)),14)
        for x in product((0,1),repeat=8):
            bits = [v<<i for i,v in enumerate(x)]
            _,out = route(bits,UP+DOWN,int.__or__,lambda a,i:a)
            self.assertEqual(out,[sum(bits)]*8)
            for n in out:
                self.assertLess(n,256)
                self.assertEqual(n.bit_count(),sum(x))
                self.assertEqual([(n>>i)&1 for i in range(8)],list(x))

    def test_count_boundary(self):
        row = {"1":(1,0,0),"2":(0,0,1),"3":(0,0,0)}
        rows = [dict(row) for _ in range(8)]
        rows[0]["1"] = (65528,0,0)
        for plan in (JOINT,SEPARATE):
            v,w = exchange(rows,plan,30)
            verify(rows,v,w,check_plan(plan))
        with self.assertRaises(ValueError):
            verify(rows,[({}, {})]*8,0,check_plan(JOINT))