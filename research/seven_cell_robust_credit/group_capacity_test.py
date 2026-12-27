"""Exercise ties and lower-dimensional intersections in both geometric checks."""
from itertools import product
from random import Random
import unittest

from group_capacity import LABELS,RULES,direct,reprove,witness
from group_common import coexist,ok
from group_support import certificate
from price_memory_review import load


def row(data,i):
    gaps = [tuple(x-y for x,y in zip(v,data[i],strict=True)) for j,v in enumerate(data) if j!=i]
    return certificate(data,i),gaps[:i],gaps[i:]


class Capacity(unittest.TestCase):
    def test_faces(self):
        a = [(1,1,1,1),(0,2,2,2),(2,0,0,0)]
        self.assertIsNotNone(witness([[row(a,0)]]))
        self.assertIsNone(witness([[row(a[::-1],2)]]))
        b = [(0,0,0,1),(0,0,1,0),(0,0,0,0)]
        v = witness([[row(b,2)]])
        self.assertTrue(v[2]>0 and v[3]>0)
        # Two component-wise constraints meet on a boundary excluded by one strict tie.
        x,y = [(2,0,0,0),(0,1,1,1)],[(0,1,1,1),(2,0,0,0)]
        self.assertIsNotNone(witness([[row(x,0)],[row(y,0)]]))
        self.assertIsNone(witness([[row(x,1)],[row(x,0)]]))

    def test_small_integers(self):
        rng = Random(5183)
        for _ in range(80):
            options = []
            for j in range(2):
                data = [tuple(rng.randrange(4) for _ in range(4)) for k in range(6)]
                if j:
                    data += [data[0]]
                values = []
                for i in range(len(data)):
                    p = row(data,i)
                    self.assertEqual(p[0] is not None,witness([[p]]) is not None)
                    if p[0] is not None:
                        self.assertTrue(ok(*p))
                        values.append(p)
                options.append(values)
            for a,b in product(*options):
                self.assertEqual(coexist(a,b),witness([[a],[b]]) is not None)

    def test_direct(self):
        stored = load("group_capacity.json")
        self.assertEqual(reprove(),stored["proofs"])
        for label in LABELS:
            for key in (label,"shared"):
                outcome = direct(label,RULES[key])
                self.assertEqual(outcome,stored["outcomes"][label][key])
                self.assertTrue(outcome["passed"])
        # No truncation of the shared menu can meet the two-panel requirement.
        for w in RULES["shared"]:
            shorter = [v for v in RULES["shared"] if v!=w]
            self.assertFalse(all(direct(k,shorter)["passed"] for k in LABELS))


if __name__=="__main__":
    unittest.main()
