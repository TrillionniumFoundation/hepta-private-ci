from unittest import TestCase
from . import fit as f


class Families(TestCase):
    def test_binning(self):
        v=[0]+[1]*12+[0,0]
        cuts=f.partition([v]*4)
        self.assertEqual(cuts,[0,2,4,6,8,10,13])
        self.assertEqual(f.collect(v,cuts),[0,2,2,2,2,2,2,0])
        small=[0,0,1,0,0,0,0,0,1]
        self.assertEqual(f.partition([small]*4),[0,2,2,2,2,2,7])

    def test_bound(self):
        good=[1]+[0]*7
        bad=[0]*7+[1]
        kept,rest=f.atoms([good,good,bad,bad])
        left,right=[f.vertices(kept,rest,k) for k in (False,True)]
        h,duo=f.solve(left,right)
        record=f.report(left,right,h,duo)
        self.assertEqual(record["nominal"],[f.R//5]*2)
        self.assertEqual(h[56],f.U)
        for j in (0,7,63):
            self.assertEqual(h[j],0)

    def test_flat(self):
        yes,no=f.atoms([[1]*8]*4)
        tables=[f.vertices(yes,no,b) for b in (False,True)]
        h,q=f.solve(*tables)
        self.assertEqual(f.report(*tables,h,q)["nominal"],[0,0])
        self.assertEqual(f.rounded([.2,.3,.5],9),[2,3,4])
