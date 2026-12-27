from fractions import Fraction as F
from itertools import product
from unittest import TestCase
from types import SimpleNamespace as NS
from ..direct_cancel_cohere.project import feasible,member
from .transport import attempt,verify,components,simplex


class Test(TestCase):
    def test_pairwise(self):
        sets = [{1},{2},{1,2}]
        p = (F(1,5),F(4,5),F(0))
        goals = [p,p,(F(1),F(0),F(0))]
        for i,j in ((0,1),(1,2),(0,2)):
            edges = feasible(sets[i],sets[j],False,False)
            self.assertTrue(member(edges,goals[i]+goals[j]))
        ids,atoms = next(components([NS(keys=a) for a in sets]))
        self.assertFalse(verify(ids,atoms,[False]*3,goals)[0])
        goals[2] = (F(2,5),F(3,5),F(0))
        self.assertTrue(verify(ids,atoms,[False]*3,goals)[0])

    def test_private(self):
        sets = [{0,i+1} for i in range(5)]
        ids,atoms = next(components([NS(keys=a) for a in sets]))
        p = [(F(i,5),F(4-i,5),F(1,5)) for i in ids]
        ok,r = verify(ids,atoms,[False]*5,p)
        self.assertTrue(ok)
        self.assertEqual(r["core"],0)

    def test_enumerated(self):
        grid = [(F(i,2),F(j,2),F(2-i-j,2)) for i in range(3) for j in range(3-i)]
        for A,B in (({0},{0}),({0,1},{0}),({0,2},{0,1})):
            ids,atoms = next(components([NS(keys=a) for a in (A,B)]))
            names = sorted(A|B)
            for b in (False,True):
                worlds = set()
                for states in product(range(3),repeat=len(names)):
                    raw = dict(zip(names,states))
                    def one(keys,base):
                        vals = [raw[i] for i in keys]
                        return 1 if 2 in vals else 4 if 1 in vals or base else 2
                    worlds.add((one(A,False),one(B,b)))
                support = feasible(A,B,False,b)
                for p,q in product(grid,repeat=2):
                    a = attempt(sorted(worlds),[p,q])[0] is not None
                    c,r = verify(ids,atoms,[False,b],[p,q])
                    self.assertEqual(a,member(support,p+q))
                    self.assertEqual(a,c)

    def test_budget(self):
        self.assertIsNone(simplex([(1,F(1))],1,maxiter=0)[0])
        self.assertIsNone(simplex([(1,F(1))],250000)[0])
