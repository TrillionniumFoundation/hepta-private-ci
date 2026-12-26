import random
import unittest
from ..direct_flight_defer.test_defer import Fake, batches
from ..direct_flight_factor.rollout import deploy
from .replay import replay, MODES


class Replay(unittest.TestCase):
    def test_whole_session(self):
        rng = random.Random(588)
        src = Fake()
        state, daily, schedule = src.initial, [], []
        for n in range(12):
            items = list(range(384))
            rng.shuffle(items)
            tasks = batches(items, [rng.randrange(8) for _ in range(128)], rng)
            day = deploy(src, tasks, n, state, "11", False, None, None)
            daily.append(day)
            schedule.append(tasks)
            state = day.end
        clocks = {k: [0, 0] for k in MODES}
        a = replay(src, daily, schedule, False, clocks)
        b = replay(src, daily, schedule, True, clocks)
        self.assertEqual(a, b)
        self.assertEqual(a[0][6], 3080+sum(day.wire for day in daily))
        self.assertEqual(a[1]["rank"][-1]-a[1]["full"][-1], 2016)
        for row in a[1].values():
            self.assertEqual(row[0]+row[1]+3080, row[-1])
            self.assertGreaterEqual(row[-1], 3080+2016+14)
