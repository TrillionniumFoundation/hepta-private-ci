import asyncio
from collections import Counter
from itertools import combinations
import os
from pathlib import Path
from secrets import token_hex
from tempfile import TemporaryDirectory
import unittest

from ....tree import answer
from ..policy import MAIN, Policy, UNIVERSE, WORLDS
from .theory import Filter, Trace


def reconstruct(env, chosen, inputs):
    trace = Trace(())
    result = []
    for i, x in enumerate(inputs):
        trace.step(x, answer(env, x), i in chosen)
        result.append((trace.current, tuple(trace.without)))
    return result


class Evidence(unittest.TestCase):
    def test_minimum(self):
        for env in (WORLDS[0], WORLDS[7], WORLDS[43]):
            inputs = MAIN[:7]
            dense = reconstruct(env, range(len(inputs)), inputs)
            live = Filter(())
            selected = set()
            for i, x in enumerate(inputs):
                if live.ask(x, True):
                    selected.add(i)
                    live.record(x, answer(env, x))
            self.assertEqual(reconstruct(env, selected, inputs), dense)
            for count in range(len(inputs)+1):
                for subset in combinations(range(len(inputs)), count):
                    if reconstruct(env, subset, inputs) == dense:
                        self.assertTrue(selected <= set(subset))

    def test_support_sets(self):
        direct = Filter(())
        self.assertTrue(direct.ask(7, True))
        direct.record(7, 1)
        self.assertFalse(direct.ask(7, False))
        self.assertTrue(direct.ask(7, True))
        self.assertEqual(direct.zero | direct.one, UNIVERSE)
        direct.record(7, 1)
        self.assertFalse(direct.ask(7, True))
        self.assertEqual(direct.zero, Policy("vote", [(7, 1)]).state)
        self.assertEqual(direct.one, 0)


ENV = ("HEPTA_CELL_BIN", "HEPTA_DELIVERY_HEAD")


@unittest.skipUnless(all(os.environ.get(k) for k in ENV), "two local programs")
class Consent(unittest.TestCase):
    def test_two_real_distinct_approvals(self):
        from host.native_cell.exercise import offline
        from .......execute import Fixture
        from ..ledger import opened
        from ..run import loaded
        from ..select.run import retract
        paths = tuple(Path(os.environ[k]) for k in ENV)

        async def example(host):
            policy = Filter(())
            events = []
            for index in range(2):
                task = token_hex(32)
                with loaded(host, Counter()) as (before, f):
                    first = int(f(7, "query") > 0)
                    self.assertEqual(first, index)
                    self.assertTrue(policy.ask(7, True))
                    reply = await host.execute("service", 7, first, task, Fixture("D"),
                                               approved=True, observe=True, snapshot=before)
                    self.assertEqual(reply, (2-index, 1))
                    events.append((task, 7, reply[1]))
                    policy.record(7, reply[1])
                    with self.assertRaisesRegex(ValueError, "retired"):
                        f(7, "query")
            self.assertNotEqual(events[0][0], events[1][0])
            old, raw, rebuilt = await retract(host, events[0][:2], [], events, WORLDS[0], Counter())
            self.assertEqual((old, raw), rebuilt[:2])

        with TemporaryDirectory() as tmp, offline(), opened(Path(tmp), *paths, "vote") as host:
            asyncio.run(example(host))


if __name__ == "__main__":
    unittest.main()
