"""Extra comparisons on generated numeric matrices and a no-identity ordering counterexample."""
from random import Random
import unittest

from .model import add, Model, zero
from .review import trained
from .contract import BUDGETS, METHODS


class Test(unittest.TestCase):
    def test_algebra(self):
        rng = Random(27)
        for n in (0, 1, 12, 200):
            raw, blocks = {}, {}
            for source in "GC":
                # Integer projections only. Excluded household deliberately has a different outcome.
                rows = [(k % 2, [1]+[rng.randrange(2) for _ in range(10)], rng.randrange(2))
                        for k in range(n)]
                raw[source] = {"held": [(0, [1]*11, 1)], "kept": rows}
                blocks[source] = zero()
                for kind, x, y in rows:
                    add(blocks[source], kind, x, y)
            reference = trained(raw, "held")
            engine = Model(blocks)
            for kind in range(2):
                for _ in range(10):
                    x = [1]+[rng.randrange(2) for _ in range(10)]
                    for key in ("L", "G", "C", "M"):
                        self.assertEqual(engine.score(key, kind, x), reference(key, kind, x))

    def test_equal_candidates(self):
        model = Model({"G": zero(), "C": zero()})
        old = [1, 0, 0, 1, 1, 0, 0, 1, 0, 1, 0]
        alt = [1, 1, 0, 1, 1, 0, 0, 0, 0, 0, 0]
        for key in METHODS:
            for budget in BUDGETS:
                fields = [[0, old]]
                first, take = model.order(key, fields, budget)
                choices = [[0, [alt, alt]]] if take else []
                scores, selected = model.finish(key, fields, first, choices)
                if take:
                    self.assertEqual(scores[0][0], scores[0][1])
                self.assertIn(selected, ([], [[0, 0]]))
