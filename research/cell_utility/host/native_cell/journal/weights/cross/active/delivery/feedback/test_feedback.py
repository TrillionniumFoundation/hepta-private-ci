import asyncio
from collections import Counter
import os
from pathlib import Path
from secrets import token_hex
from tempfile import TemporaryDirectory
import unittest

from ..model import forward
from .policy import ARMS, FEATURES, MAIN, ORDERS, Policy, SUPPORT, TEST, WORLDS, dot
from .theory import credit, rollout


class Algebra(unittest.TestCase):
    def test_conditions(self):
        self.assertEqual((len(WORLDS), len(TEST), len(FEATURES)), (120, 41, 64))
        for order in ORDERS.values():
            self.assertEqual(sorted(order), list(TEST))
        self.assertTrue(all(mask.bit_count() == 60 for mask in SUPPORT))

    def test_step(self):
        policy = Policy("step")
        for i, x in enumerate(MAIN):
            target = i % 2
            prev = policy.code[:]
            gradient = (dot(prev, FEATURES[x])-1024*(2*target-1))/61
            policy.update(x, target)
            self.assertEqual(policy.code, [round(u-gradient*z)
                                            for u, z in zip(prev, FEATURES[x])])
            self.assertLessEqual(abs(dot(policy.code, FEATURES[x])-1024*(2*target-1)), 30)
            self.assertEqual(policy.predict(x), target)
        for x in range(64):
            self.assertEqual(int(forward(policy.weights(), x) >= 0), policy.predict(x))

    def test_skip_after_decision(self):
        history = [(7, 1), (11, 0), (19, 1)]
        actions = rollout("step", [], history, True)
        self.assertEqual(actions[0], 0)
        stats = credit("step", [], history, [a != y for a, (_, y) in zip(actions, history)])
        self.assertGreaterEqual(stats["zero"], 1)
        self.assertEqual(stats["positive"]+stats["zero"]+stats["negative"], 3)


ENV = ("HEPTA_CELL_BIN", "HEPTA_DELIVERY_HEAD")


@unittest.skipUnless(all(os.environ.get(k) for k in ENV), "local model and observation binaries")
class Service(unittest.TestCase):
    def exercise(self, check):
        from host.native_cell.exercise import offline
        from .ledger import opened
        paths = tuple(Path(os.environ[k]) for k in ENV)
        with TemporaryDirectory() as tmp, offline(), opened(Path(tmp), *paths, "vote") as obj:
            asyncio.run(check(obj))

    def test_order_and_retirement(self):
        from ......execute import Fixture
        from .run import loaded, withdrawal

        async def check(owner):
            task = token_hex(32)
            q = MAIN[0]
            with loaded(owner, Counter()) as (snapshot, f):
                self.assertEqual(f(q, "query"), -1)
                fixture = Fixture("D")
                with self.assertRaises(ValueError):
                    await owner.execute("service", q, 0, task, fixture, snapshot=snapshot)
                with self.assertRaisesRegex(ValueError, "order mismatch"):
                    await owner.execute("service", q, 1, task, fixture, snapshot=snapshot,
                                        approved=True, observe=True)
                self.assertFalse(fixture.actual)
                got = await owner.execute("service", q, 0, task, fixture, snapshot=snapshot,
                                          approved=True, observe=True)
                self.assertEqual(got, (2, 1))
                self.assertEqual(fixture.actual, ["S", "D"])
                with self.assertRaisesRegex(ValueError, "retired"):
                    f(q, "query")
            with loaded(owner, Counter()) as (next_version, f):
                self.assertEqual(f(q, "query"), 1)
                test = Fixture("D")
                got = await owner.execute("service", q, 1, token_hex(32), test, snapshot=next_version,
                                          approved=True, observe=True)
                self.assertEqual((got, test.actual), ((1, 1), ["D"]))
            state = SUPPORT[q]
            x = next(x for x in TEST if 60 > (state & SUPPORT[x]).bit_count() > 30)
            with loaded(owner, Counter()) as (third, f):
                self.assertEqual(f(x, "query"), 1)
                test = Fixture("S")
                got = await owner.execute("service", x, 1, token_hex(32), test, snapshot=third,
                                          approved=True, observe=True)
                self.assertEqual((got, test.actual), ((2, 0), ["D", "S"]))
            meter = Counter()
            await withdrawal(owner, ARMS[1], [], [(q, 1), (q, 1), (x, 0)], task,
                             WORLDS[0], meter)
            self.assertEqual(meter["before_n"], 1)
            self.assertEqual(meter["after_n"], 41)
            self.assertEqual(owner.meter["feedback_n"], 3)

        self.exercise(check)

    def test_unobserved_and_failed(self):
        from agents.exceptions import UserError
        from ......execute import Fixture

        async def check(owner):
            snap = owner.compile()
            self.assertEqual(await owner.execute("service", 7, 0, token_hex(32), Fixture("S"),
                                                 snapshot=snap, approved=True), (1, None))
            with self.assertRaisesRegex(UserError, "missing terminal") as failed:
                await owner.execute("service", 11, 0, token_hex(32), Fixture("neither"),
                                    snapshot=snap, approved=True, observe=True)
            self.assertIsInstance(failed.exception.__cause__, ValueError)
            self.assertEqual(owner.compile().count, 0)
            self.assertEqual(owner.meter["feedback_n"], 0)

        self.exercise(check)

    def test_interrupted_grant(self):
        from stream_owner import opaque

        async def check(owner):
            snap = owner.compile()
            task = token_hex(32)

            class Interrupt:
                calls = 0

                def probe(self, name):
                    self.calls += 1
                    owner.revoke(owner.grants[opaque(task)][2])
                    return "E"

            market = Interrupt()
            with self.assertRaises((PermissionError, ValueError)):
                await owner.execute("service", 7, 0, task, market, snapshot=snap,
                                    approved=True, observe=True)
            self.assertEqual(market.calls, 1)
            self.assertEqual(owner.meter["feedback_n"], 0)
            self.assertFalse(owner.db.execute("SELECT 1 FROM cell_counts").fetchall())

        self.exercise(check)


if __name__ == "__main__":
    unittest.main()
