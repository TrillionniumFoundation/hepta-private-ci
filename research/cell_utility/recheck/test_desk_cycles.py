from itertools import combinations,permutations
import unittest
from .desk_cycles import Cyclic

SCORES = [[1.0]*5 for _ in range(60)]


def cycles(maximum):
    tables = set()
    for size in range(3,maximum+1):
        for p in permutations(range(5),size):
            tables.add(frozenset(tuple(sorted(e)) for e in zip(p,p[1:]+p[:1])))
    return tables


class Cycles(unittest.TestCase):
    def test_all(self):
        edges = list(combinations(range(5),2))
        for method,limit in (("triangle",3),("short",5)):
            all_ = cycles(limit)
            for k in range(1024):
                current = {p for j,p in enumerate(edges) if k>>j&1}
                accepted = set().union(*(c for c in all_ if c<=current))
                for order in (sorted(current),sorted(current,reverse=True)):
                    v = Cyclic(SCORES,method)
                    for edge in order:
                        v.learn(edge,True)
                    self.assertEqual(v.certified,accepted)
                    # On five points any two cycles intersect.
                    self.assertEqual(bool(v.group(0)),len(set().union(*accepted))==5)

    def test_contamination(self):
        v = Cyclic(SCORES,"triangle")
        for triple in ((0,1,2),(2,3,4)):
            for edge in combinations(triple,2):
                v.learn(edge,True)
        # If 4 belongs to another group, edges 24 and 34 suffice to mislead.
        self.assertEqual(v.group(4),tuple(range(5)))
        self.assertEqual(len(v.certified),6)
        self.assertEqual(len(v.pop()),6)
