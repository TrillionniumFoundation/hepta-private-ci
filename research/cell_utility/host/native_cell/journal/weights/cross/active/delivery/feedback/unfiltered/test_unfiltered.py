import asyncio
from itertools import combinations
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from .theory import curve, order, rule, votes


class Budget(unittest.TestCase):
    def test_order(self):
        inputs = (56, 11, 13, 59, 48)
        costs = curve(7, inputs)
        for k in range(len(inputs)+1):
            best = max(sum(abs(60-2*votes(7, x)) for x in group)
                       for group in combinations(inputs, k))
            self.assertEqual(costs[k]["saved"], best)
        self.assertEqual(votes(7, 56), 40)
        self.assertEqual((rule(40, 0), rule(40, 1)), (1, 0))

    def test_no_free_status(self):
        self.assertEqual((rule(30, 0), rule(30, 1)), (0, 0))
        for k in range(61):
            self.assertEqual(any(rule(k, y) for y in (0, 1)), k != 30)


ENV = ("HEPTA_CELL_BIN", "HEPTA_REBIND_HEAD")


@unittest.skipUnless(all(os.environ.get(k) for k in ENV), "local native programs")
class OneTask(unittest.TestCase):
    def test_source_and_consumer(self):
        from host.native_cell.exercise import offline
        from .run import trial
        paths = tuple(Path(os.environ[k]) for k in ENV)
        world = (7, 1, "any")
        with offline():
            for mode, z, name in (("consumer", 7, "spontaneous"), ("source", 0, "prior")):
                with TemporaryDirectory() as tmp:
                    tasks = (56,) if z == 7 else (7, 56)
                    public = tuple((x, x in order(z, tasks), votes(z, x)) for x in tasks)
                    data, obs = asyncio.run(trial(Path(tmp), paths, name, world,
                                                  (z, public), mode, inputs=(7, 56)))
                    self.assertEqual(len(obs), 2)
                    self.assertEqual(data["review"]["denied"], len(order(z, tasks)))
                    self.assertEqual(data["service"]["tasks"], 2)
                    self.assertEqual(data["feedback"]["feedback_n"], 1)
                    self.assertEqual(data["checks"][mode], 1)


if __name__ == "__main__":
    unittest.main()
