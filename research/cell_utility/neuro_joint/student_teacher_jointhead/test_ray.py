"""Tiny nonzero starts and exact boundary checks without the official teacher head inventory."""
from pathlib import Path
from random import Random
import os
import unittest

from . import ray as e


class TestRay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=e.m.examples(e.m.lines.u.environment(Path(os.environ["TAU_REPO"])))
        cls.prepared=e.margins(cls.data)
        cls.caps=e.m.limits(cls.data)

    def test_box(self):
        for base in (e.m.NONE,tuple(e.m.LIMIT for _ in range(85))):
            k=e.maximum(base)
            self.assertLessEqual(max(map(abs,e.step(base,k))),e.m.LIMIT)
            self.assertGreater(max(map(abs,e.step(base,k+1))),e.m.LIMIT)

    def test_start(self):
        random=Random(145)
        vectors=[e.m.NONE,e.V,tuple(-k for k in e.V)]
        vectors.extend(tuple(random.randint(-3,3) for _ in range(85)) for i in range(2))
        for base in vectors:
            needed,proof=e.solve(self.prepared,base)
            for tag,k in needed.items():
                labels=[key for key in self.caps if tag=="joint" or key.startswith(tag+"/")]
                got=e.m.evaluate(self.data,e.step(base,k))["hits"]
                self.assertTrue(all(got[z]==self.caps[z] for z in labels))
                if k:
                    prev=e.m.evaluate(self.data,e.step(base,k-1))["hits"]
                    self.assertTrue(any(prev[z]<self.caps[z] for z in labels))
        self.assertEqual(e.solve(self.prepared,e.m.NONE)[0]["joint"],1)
        self.assertEqual(e.solve(self.prepared,e.V)[0]["joint"],0)
