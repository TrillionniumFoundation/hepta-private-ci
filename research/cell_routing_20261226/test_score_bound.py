from itertools import permutations,product
import unittest

import numpy as np

from score_bound import Units,active,local_conflict,pairs
from score_opt import find,cycles,network,odd
from score_verify import closure,certify,realize


class Rankings(unittest.TestCase):
    def test_every_three_vertex_labelling(self):
        arcs = list(permutations(range(3),2))
        for flags in product((-1,0,1),repeat=len(arcs)):
            e = [(i,j,t) for (i,j),t in zip(arcs,flags) if t>=0]
            possible = any(all(s[j]>=s[i]+t for i,j,t in e) for s in product(range(3),repeat=3))
            self.assertEqual(local_conflict(e),not possible)
            self.assertEqual(closure(e),not possible)
            if possible:
                z = realize({0:e},3)
                self.assertTrue(all(z[j]>=z[i]+t for i,j,t in e))
        for t in (1,0):
            self.assertEqual(closure([(0,0,t)]),bool(t))
            self.assertEqual(local_conflict([(0,0,t)]),bool(t))

    def test_triple(self):
        g = {0:((0,1,1),),1:((1,2,0),),2:((2,0,0),)}
        self.assertEqual(pairs(g),set())
        self.assertEqual(cycles(network(g),np.zeros(3)),{(0,1,2)})
        self.assertEqual(cycles(network(g),np.ones(3)),set())
        with self.assertRaises(ValueError):
            realize(g,3)
        g[3] = ((0,3,0),(4,5,0),(5,4,0))
        self.assertEqual(set(active(g,6)),{0,1,2})
        proof = find(Units(4,4,4,4,g,6))
        self.assertEqual(len(proof["drop"]),1)
        self.assertEqual(certify(sorted(list(g.values())[:3]),[1]*3,proof["denominator"],
                                 proof["terms"])["excluded"],1)
        self.assertEqual(find(Units(1,1,1,1,{0:()},1))["drop"],[])

    def test_odd_cycle_and_overdraft(self):
        # Each pair conflicts on its own independent feature pair.
        v = [((0,1,1),(4,5,0)),((1,0,0),(2,3,1)),((3,2,0),(5,4,1))]
        dp = pairs(dict(enumerate(v)))
        self.assertEqual(odd(np.full(3,0.5),dp),{(2,(0,1,2))})
        self.assertEqual(certify(v,[1,1,1],1,[[1,2,[0,1,2]]])["excluded"],2)
        for invalid in ([[2,2,[0,1,2]]],[[1,2,[0,1,1]]],[[True,2,[0,1,2]]],[[1,1,[1,3]]]):
            with self.assertRaises(ValueError):
                certify(v,[1,1,1],1,invalid)
        with self.assertRaises(ValueError):
            certify([v[0],v[1],()], [1]*3,1,[[1,2,[0,1,2]]])

    def test_shared_classes(self):
        edges = {i:((1,0,1),) for i in range(4)}
        edges[4] = ((0,1,0),)
        u = Units(5,5,5,5,edges,2)
        p = find(u)
        self.assertEqual(p["drop"],[0])
        self.assertEqual(certify(sorted(set(edges.values())),[1,4],p["denominator"],p["terms"])["excluded"],1)


if __name__=="__main__":
    unittest.main()
