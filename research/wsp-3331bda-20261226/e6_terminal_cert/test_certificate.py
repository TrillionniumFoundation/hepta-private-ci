"""Tiny exhaustive and mutation tests. No checkpoint required."""
from fractions import Fraction as F
from itertools import product
import unittest

from cover import partition,endpoint
from proof import policy,occupancy,Bound,optimize
from witness import least
from service import surcharge
from model import rounded,lattice,S,B


def toy():
    # Third event is impossible, second state is an exact 95% endpoint.
    return [(0,0,10,((2,7,((1,1),(6,2),(0,3))),)),
            (1,3,19,()),(1,4,1,()),(1,7,10,())]


def tiny_plans(allow):
    terminals=(0,4,5) if allow else (4,5)
    return [(a,4,4,4) for a in terminals]+[(2,*q) for q in product(terminals,repeat=3)]


def transform(distribution,t,g):
    return (distribution['mean']-distribution['calls']/100 - F(t,4*g)
            -5*sum(F(max(0,l-t),g)*w for l,w in distribution['pmf']))


class TestCertificate(unittest.TestCase):
    def test_bruteforce(self):
        nodes=toy()
        for allow in (True,False):
            hist=[occupancy(nodes,[0],20,p,[0]) for p in tiny_plans(allow)]
            upper=Bound(nodes,[0],20,8)
            ranking=[]
            for t in upper.knots:
                values=[transform(u,t,20) for u in hist]
                result,plan,_=policy(nodes,[0],20,t,allow)
                self.assertEqual(result,max(values))
                self.assertEqual(transform(occupancy(nodes,[0],20,plan,[0]),t,20),result)
                ranking.append((result,t))
            ranking.sort(reverse=True)
            # Start at a deliberately suboptimal knot.
            best,anchor,plan,evidence=optimize(upper,ranking[-1][1],allow)
            self.assertEqual(best,ranking[0][0])
            self.assertEqual(best,max(u['J'] for u in hist))
            self.assertEqual(evidence['knot_gap']['value'],float(best-ranking[1][0]))
            self.assertEqual(best,occupancy(nodes,[0],20,plan,[0])['J'])

    def test_nested_intervals(self):
        nodes=toy()
        for allow in (True,False):
            b=Bound(nodes,[0],20,3)
            u=[occupancy(nodes,[0],20,p,[0]) for p in tiny_plans(allow)]
            for i,l in enumerate(b.knots):
                for r in b.knots[i:]:
                    top=b.upper(l,r,allow)
                    self.assertEqual(top,endpoint(nodes,[0],20,allow,l,r,b.den))
                    for t in (l,r,F(l+r,2)):
                        self.assertGreaterEqual(F(top,b.den),max(transform(x,t,20) for x in u))

    def test_partition_rejects(self):
        ok=[[0,0,1],[2,4,-1]]
        partition(ok,5,1)
        for v in (ok[:1],ok[::-1],ok+[ok[-1]],[[0,1,1],ok[1]],
                  [[0,0,0],[3,4,0]],[[0,0,0],[2,5,0]],[[False,0,0],ok[1]]):
            with self.assertRaises(ValueError):
                partition(v,5,1)

    def test_mass_atom(self):
        g=20
        nodes=[(0,0,19,())]
        u=occupancy(nodes,[0],g,[5],[0])
        self.assertEqual((u['lower'],u['upper']),(-20,20))
        self.assertEqual(u['cvar'],1)
        self.assertEqual(u['mean'],F(9,10))
        nodes=[(0,0,20,()),(0,0,0,())]
        m=occupancy(nodes,[0,1],g,[5,5],[0,1])
        self.assertEqual((m['mean'],m['cvar']),(0,1))

    def test_rounding(self):
        for k in (0,1,2,3,S-1):
            self.assertEqual(rounded((2*k+1)*B//(2*S)),k+(k&1))
        self.assertEqual(lattice((1,1,1),3),(S//3+1,S//3,S//3))
        self.assertEqual(lattice((0,0,1),1),(0,0,S))

    def test_minimum_edits(self):
        # Root switch costs one change. A second change is needed only on a live child.
        rows=toy()
        old=[4,4,4,4]
        targets=[(2,),(4,),(5,),(5,)]
        need,changed=least(rows,[0],old,targets)
        self.assertEqual(need,2)
        self.assertEqual(changed,[2,4,5,4])
        self.assertEqual(least(rows,[0],old,targets,[(4,)]*4),(None,None))

    def test_fractional_service(self):
        gaps=[F(4),F(3),F(1)]
        self.assertEqual(surcharge(gaps,4,F(1,4)),0)
        self.assertEqual(surcharge(gaps,4,F(5,8)),F(5,8))
        self.assertEqual(surcharge(gaps,4,F(1)),2)


if __name__=='__main__':
    unittest.main()
