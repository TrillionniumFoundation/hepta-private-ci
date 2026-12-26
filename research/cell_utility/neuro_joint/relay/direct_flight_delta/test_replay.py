from pathlib import Path
import random
from tempfile import TemporaryDirectory
import unittest

from ..direct_flight_defer.test_defer import Fake, batches
from ..direct_flight_factor.rollout import deploy
from .build import build
from .kernel import Native
from .codec import combine
from .replay import bill, replay


class Replay(unittest.TestCase):
    def test_equivalence(self):
        rng = random.Random(890)
        with TemporaryDirectory() as tmp:
            _, calls, _, _ = build(Path(tmp))
            native = {"python": combine, "c": Native(calls["c"]), "hia": Native(calls["hia"])}
            order = ("legacy", "python", "hia", "c")
            clocks = {k: [0, 0] for k in order}
            state = 1
            for j in range(12):
                items = list(range(384))
                rng.shuffle(items)
                tasks = batches(items, [rng.randrange(8) for _ in range(128)], rng)
                day = deploy(Fake(), tasks, j, state, "11", False, None, None)
                a = replay(Fake(), day, tasks, j, order, native, clocks)
                b = replay(Fake(), day, tasks, j, order[::-1], native, clocks)
                self.assertEqual(a, b)
                self.assertGreaterEqual(bill(a)[-1], 0)
                state = day.end
