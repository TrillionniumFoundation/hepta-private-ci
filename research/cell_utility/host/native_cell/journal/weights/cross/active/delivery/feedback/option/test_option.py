import asyncio
from itertools import combinations
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from ....tree import answer
from ..policy import WORLDS
from .planner import build


def enumerate_costs(worlds, tasks, feedback, menu, paid=False, i=0):
    if i == len(tasks):
        return [(0, 0, 0)]
    group = [[h for h in worlds if answer(h, tasks[i]) == b] for b in (0, 1)]
    first = min(map(len, group))

    def children(parts, index, used):
        tuples = [(0, 0, 0)]
        for part in parts:
            if part:
                extra = enumerate_costs(part, tasks, feedback, menu, used, index)
                tuples = [(x+u, y+v, z+w) for x, y, z in tuples for u, v, w in extra]
        return tuples

    later = children(group if i in feedback else [worlds], i+1, paid)
    result = [(x+first, y, z) for x, y, z in later]
    if not paid:
        for q in menu:
            sides = [[h for h in worlds if answer(h, q) == b] for b in (0, 1)]
            cost = len(worlds)+len(sides[1])
            for x, y, z in children(sides, i, True):
                result.append((x+cost, y+cost, z+len(worlds)))
    return result


class Price(unittest.TestCase):
    def test_exhaustive(self):
        tasks = (7, 11, 13, 19)
        menu = (0, 3, 63)
        for n in range(5):
            for slots in combinations(range(4), n):
                count = 9
                plan = build(tasks, slots, menu, (1 << count)-1)
                optimum = min(enumerate_costs(WORLDS[:count], tasks, slots, menu))
                self.assertEqual(plan.values["option"], optimum)

    def test_reject(self):
        with self.assertRaises(ValueError):
            build([7, 11], (0,), (7,))
        with self.assertRaises(ValueError):
            build([7, 11], (2,))


ENV = ("HEPTA_CELL_BIN", "HEPTA_REBIND_HEAD")


@unittest.skipUnless(all(os.environ.get(k) for k in ENV), "local native programs")
class Programs(unittest.TestCase):
    def test_reset(self):
        from host.native_cell.exercise import offline
        from .run import ARMS, trial
        paths = tuple(Path(os.environ[k]) for k in ENV)
        plans = (build((7, 11, 13), (0, 2)), build((19, 21, 22), (1,)))
        with offline():
            for world in ((7, 0, "one"), (56, 1, "parity")):
                all_logs = {}
                for arm in ARMS:
                    with TemporaryDirectory() as tmp:
                        result, all_logs[arm] = asyncio.run(
                            trial(Path(tmp), paths, world, arm, plans))
                    a, b = result["1"], result["2"]
                    self.assertEqual(a["checks"]["revoked"], a["feedback"]["feedback_n"])
                    self.assertEqual(a["checks"]["stale"], 1)
                    self.assertEqual(b["checks"]["empty"], 1)
                    self.assertEqual(b["service"]["confirmed"], 1)
                    if arm in ("fixed", "natural"):
                        self.assertEqual(b["lesson"]["tasks"], int(arm == "fixed"))
                self.assertEqual(all_logs["option"], all_logs["hand"])


if __name__ == "__main__":
    unittest.main()
