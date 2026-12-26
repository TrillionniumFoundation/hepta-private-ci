"""Compare elimination to a finite lattice oracle. Check all zero-base head ties."""
from collections import Counter
from itertools import product
from random import Random
import unittest

from . import sparse as q

s=q.s


class TestEdits(unittest.TestCase):
    def test_lattice(self):
        random=Random(303)
        stats=Counter()
        for n in (1,2,3):
            cube=list(product(range(-2,3),repeat=n))
            for _ in range(300):
                rows={}
                for i in range(n):
                    for sign in (1,-1):
                        rows[tuple(int(j==i)*sign for j in range(n))]=-2
                for _ in range(random.randrange(1,9)):
                    x=tuple(random.randrange(-4,5) for _ in range(n))
                    if any(x):
                        q.insert(rows,x,random.randrange(-8,9))
                feasible={v for v in cube if s.validate(rows.items(),v)}
                point=q.integer(rows,n,stats)
                if feasible:
                    self.assertIn(point,feasible)
                else:
                    self.assertIsNone(point)
        self.assertGreater(stats["split"],0)

    def test_bounds(self):
        self.assertTrue(q.insert({},(0,0),0))
        self.assertFalse(q.insert({},(0,0),1))
        rows={}
        q.insert(rows,(2,-4),-7)
        self.assertEqual(rows,{(1,-2):-3})
        q.insert(rows,(4,-8),7)
        self.assertEqual(rows,{(1,-2):2})

    def test_ties(self):
        examples,system,proof=s.build()
        self.assertEqual(len(examples),48)
        self.assertEqual(len(system),39)
        self.assertEqual(proof["counts"][3]["tied"],4)
        start=[0]*s.WIDTH
        patch,search=q.search(system,start)
        self.assertEqual(search["radius"],1)
        self.assertEqual(search["nonzero"],3)
        self.assertEqual(search["trace"][-1]["viable"],24)
        edited=s.changed(start,patch)
        self.assertEqual(s.measure(examples,edited)["hits"],{1:132,2:220,3:264})
        self.assertEqual(q.search(system,edited)[0],{})
        for j in patch:
            dropped=tuple(0 if i==j else w for i,w in enumerate(edited))
            self.assertFalse(s.validate(system,dropped))
            self.assertLess(s.measure(examples,dropped)["hits"][3],264)

    def test_full_rank(self):
        cases,system,_=s.build()
        self.assertTrue(all(len(c.groups)==2**len(c.state.seen)-1 for c in cases))
        random=Random(305)
        for _ in range(40):
            weights=tuple(random.randrange(-3,4) for i in range(s.WIDTH))
            reached=s.measure(cases,weights)["hits"]=={1:132,2:220,3:264}
            self.assertEqual(reached,s.validate(system,weights))
