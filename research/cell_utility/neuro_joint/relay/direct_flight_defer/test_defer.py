from dataclasses import dataclass
import json
import random
import unittest

from ..direct_flight_period.observed import Observation
from ..direct_flight_shared.rollout import calendar as original
from .rollout import calendar, deploy
from .synthetic import exhaustive, counterexamples
from .run import HERE


@dataclass(frozen=True)
class Item:
    key: int
    profile: int
    support: int
    witness: tuple
    transfer: bool


class Fake:
    initial = 1
    setup = {"scans": 5}

    @staticmethod
    def selected(q, a):
        if a:
            return Observation(8 if q.transfer else None, dict(q.witness), 1, 4, "transfer")
        price = 6 if q.support & (1 << q.profile) else None
        return Observation(price, {q.key: q.support | 8}, 1, 1, "direct")


def batches(slots, masks, rng=None):
    rows = []
    for t in range(48):
        cells = []
        for j, x in enumerate(slots[t*8:t*8+8]):
            key, p = divmod(x, 3)
            clues, ok = (), True
            if rng is not None:
                a = rng.randrange(128)
                y = masks[a] & rng.randrange(8)
                if y and a != key:
                    clues = ((a, y),)
                ok = bool(rng.randrange(2))
            cells.append((Item(key, p, masks[key], clues, ok), x, j))
        rows.append(cells)
    return rows


class Deferred(unittest.TestCase):
    def test_synthetic(self):
        actual = dict(finite=exhaustive(), counterexamples=counterexamples())
        self.assertEqual(json.loads(json.dumps(actual)), json.loads((HERE/"synthetic.json").read_bytes()))

    def test_must_repair(self):
        order = list(range(384))
        order[0], order[1] = order[1], order[0]
        order[1], order[80] = order[80], order[1]
        order[2], order[160] = order[160], order[2]
        day = batches(order, [3]+[0]*127)
        src = Fake()
        a, _ = deploy(src, day, 1, "always", False)
        b, ledger = deploy(src, day, 1, "defer", False)
        c, miss = deploy(src, day, 1, "forget", True)
        self.assertEqual((a.end, b.end, c.end), (3, 3, 1))
        self.assertEqual((ledger["repair"], miss["forgotten"]), (1, 1))
        self.assertEqual(a.choice, b.choice)
        self.assertEqual(b.choice, c.choice)
        self.assertNotEqual(a.publication, b.publication)
        bn, _ = deploy(src, day, b.end, "defer", True)
        cn, _ = deploy(src, day, c.end, "forget", True)
        self.assertNotEqual(bn.choice[0], cn.choice[0])
        self.assertRaises(ValueError, deploy, src, batches([0]*384, [3]*128), 1, "defer", False)

    def test_calendar(self):
        rng = random.Random(401)
        slots, days = list(range(384)), []
        for j in range(12):
            rng.shuffle(slots)
            days.append(batches(slots, [rng.randrange(8) for _ in range(128)], rng))
        src = Fake()
        first, paths, detail = calendar(src, days, False)
        second, opposite, replay = calendar(src, days, True)
        self.assertEqual((first, paths, detail), (second, opposite, replay))
        base = original(src, days, False)[0]
        self.assertEqual(first["always"], base["joint_merge"])
        self.assertEqual(detail["defer"]["changed_arms"], 0)
        self.assertEqual(detail["equal"]["day_mismatch"], 0)
