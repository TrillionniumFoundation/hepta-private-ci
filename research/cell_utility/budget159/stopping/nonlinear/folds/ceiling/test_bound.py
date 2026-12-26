from itertools import combinations, product
from random import Random
import unittest

if __package__:
    from .bound import certify,layouts,trie
else:
    from bound import certify,layouts,trie


def brute(rows):
    for size in reversed(range(len(rows)+1)):
        for ids in combinations(range(len(rows)),size):
            selected = {}
            if all(selected.setdefault(x,y)==y for i in ids for x,y in rows[i]):
                return size


def actions(rows):
    keys = sorted({x for row in rows for x,y in row})
    def hits(v):
        table = dict(zip(keys,v,strict=True))
        return sum(all(table[x]==y for x,y in row) for row in rows)
    return max(hits(v) for v in product((0,1),repeat=len(keys)))


class LookupTests(unittest.TestCase):
    def test_conflicting_plurality(self):
        rows = [[(0,0),(1,1)],[(0,1),(1,0)]]
        out = certify(rows)
        self.assertEqual((out["majority"],out["upper"]),(0,1))
        self.assertEqual(certify([[(0,0),(0,1)]])["upper"],0)

    def test_small_binary(self):
        alphabet = list(product(range(2),repeat=2))
        trials = list(product(alphabet,repeat=2))
        for rows in combinations(trials,3):
            x = certify(rows)
            self.assertEqual(x["lower"],actions(rows))
            self.assertEqual(x["upper"],brute(rows))

    def test_graphs(self):
        rng = Random(472)
        for _ in range(70):
            rows = [[(rng.randrange(4),rng.randrange(3)) for _ in range(rng.randint(1,5))]
                    for i in range(10)]
            last = 0
            for kind,query in layouts(rows):
                actual = brute(query)
                proof = certify(query)
                self.assertEqual(proof["lower"],actual)
                self.assertEqual(proof["upper"],actual)
                self.assertGreaterEqual(actual,last)
                last = actual
            self.assertEqual(trie(rows),last)
