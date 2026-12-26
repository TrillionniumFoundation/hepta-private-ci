import asyncio
from itertools import product
import os
from pathlib import Path
from tempfile import gettempdir
import unittest

from host.native_cell.exercise import offline
from host.native_cell.owner import expected
from prefix import Q
from ..drift.panel import TEACHERS, select
from ..drift.test_drift import examples
from .model import ARMS, add, decode, payload, plans, votes
from .run import experiment, match
from .stats import Ledger, replace


class Small(unittest.TestCase):
    def test_canonical(self):
        for length in range(8):
            for words in product((1, 2), repeat=length):
                original = (words, (), (1, 2))
                for q in ([Q//2]*5, [Q]*5, [Q, 0, 0, Q, 0], None):
                    raw, _ = payload(original, q)
                    self.assertEqual(decode(3, raw, q), original)
                    for altered in (raw[:-1], raw+b"\0"):
                        with self.assertRaises(ValueError):
                            decode(3, altered, q)
        self.assertEqual(decode(1, payload(((1,)*64,), None)[0], None), ((1,)*64,))

    def test_source_switch(self):
        feed = {"gpt": ((), (1,), (2,)), "claude": ((1,), ()), "o4": ((1, 2),)}
        self.assertEqual(match({}, 0), ((), ()))
        self.assertEqual(match(feed, 2), (feed["o4"], feed["gpt"][-1:]))
        self.assertEqual(match(feed, 0), (feed["gpt"][-2:], feed["claude"]))

    def test_non_dominance(self):
        base = votes([(), (1,)])
        c, f = votes([()]), votes([(2, 2)])
        raw = dict(L=base, C=add(base, c), F=add(base, f), J=add(add(base, c), f))
        values, covered = plans({k: (expected(x), x) for k, x in raw.items()})
        self.assertEqual(covered, [True, False, False, False, False])
        self.assertEqual(values["G"][0], values["C"][0])
        self.assertEqual(values["G"][2], values["F"][2])
        a, b = values["C"][0], values["F"][0]
        self.assertEqual([replace(a, b, k) for k in range(3)], [-1, 1, 1])
        for item, delta in (((), -1), ((1,), 1), ((2,), 0)):
            # At the first position, the same observations can help, harm or leave length alone.
            self.assertEqual(payload([item], [a]*5)[1]-payload([item], [b]+[a]*4)[1], delta)

    def test_threshold(self):
        for a, b, x, y in product(range(8), repeat=4):
            a1 = expected([[a, b]])[0] > Q//2
            b1 = expected([[a+x, b+y]])[0] > Q//2
            self.assertEqual((a1, b1), (b-a > 0, b-a+y-x > 0))


@unittest.skipUnless(os.environ.get("HEPTA_CELL_BIN"), "native executable")
class Offline(unittest.TestCase):
    def test_swap(self):
        gettempdir()
        worker = Path(os.environ["HEPTA_CELL_BIN"])
        _, trained = select(examples())
        held = {t: [((1,)*i, ()), ((1,), (2, 1)), ((),)] for i, t in enumerate(TEACHERS)}
        ledger = Ledger()
        with offline():
            data = asyncio.run(experiment("retail", worker, trained, held, ledger))
        self.assertEqual(data["outcome"]["stats"]["deliveries"], 9*len(ARMS))
        self.assertEqual(data["stages"]["J"]["same_equal_table"], 1)
        self.assertEqual(data["ipc"]["stale/J"]["n"], 6*3+1)
        self.assertEqual(data["ipc"]["fallback_verify"]["n"], 9)
        self.assertEqual(data["ipc"]["denied/F"]["n"], 6)
        report = ledger.summary()
        self.assertEqual(report["trials"]["groups"]["warm"][0][0], 6)
        self.assertEqual(report["steps"]["groups"]["all"][0][0], data["ipc"]["decision"]["n"])
