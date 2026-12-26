"""Authorization changes observed on one real host clock in both check orders."""
import asyncio
from pathlib import Path
import os
from secrets import token_hex
from tempfile import TemporaryDirectory
import time
import unittest

ENV = ("HEPTA_CELL_BIN", "HEPTA_REBIND_HEAD")


@unittest.skipUnless(all(os.environ.get(k) for k in ENV), "two local programs")
class Live(unittest.TestCase):
    def trial(self, method, action):
        from host.native_cell.exercise import offline
        from .run import opened
        programs = tuple(Path(os.environ[k]) for k in ENV)
        with TemporaryDirectory() as tmp, offline(), opened(Path(tmp), *programs, method) as host:
            action(host)

    def same(self, owner, expected, snap=None):
        self.assertTrue(owner.db.in_transaction)
        for order in (("row", "join"), ("join", "row")):
            for method in order:
                if expected is None:
                    owner.verify(method, snap)
                else:
                    with self.assertRaises(expected):
                        owner.verify(method, snap)

    def test_withdrawal(self):
        from .......execute import Fixture

        async def check(owner):
            snap = owner.compile()
            grants = []
            for i in range(2):
                task = token_hex(32)
                grants.append(task)
                got = await owner.execute("service", 7, i, task, Fixture("D"), approved=True,
                                          observe=True, snapshot=snap)
                self.assertEqual(got, (2-i, 1))
                with owner.host._transaction():
                    self.same(owner, ValueError, snap)
                snap = owner.compile()
                with owner.host._transaction():
                    self.same(owner, None, snap)
            for i, task in enumerate(grants):
                owner.retract(task)
                with owner.host._transaction():
                    self.same(owner, ValueError, snap)
                    self.same(owner, None)
                new = owner.compile()
                self.assertNotEqual(snap.bundle.pin, new.bundle.pin)
                self.assertEqual(new.bundle.weights == snap.bundle.weights, i == 0)
                with owner.host._transaction():
                    self.same(owner, ValueError, snap)
                    self.same(owner, None, new)
                snap = new
            self.assertEqual(owner.revoke(owner.reader[2]), 1)
            with owner.host._transaction():
                self.same(owner, PermissionError, snap)

        for mode in ("row", "join"):
            self.trial(mode, lambda owner: asyncio.run(check(owner)))

    def test_incomplete_and_interrupted(self):
        from agents.exceptions import UserError
        from .......execute import Fixture
        from stream_owner import opaque

        async def check(owner):
            snap = owner.compile()
            with self.assertRaisesRegex(UserError, "missing terminal"):
                await owner.execute("service", 7, 0, token_hex(32), Fixture("neither"),
                                    approved=True, observe=True, snapshot=snap)
            self.assertEqual(owner.compile().count, 0)
            with owner.host._transaction():
                self.same(owner, None, snap)
            task = token_hex(32)

            class Interrupt:
                calls = 0

                def probe(self, name):
                    self.calls += 1
                    owner.revoke(owner.grants[opaque(task)][2])
                    return "E"

            market = Interrupt()
            with self.assertRaises((PermissionError, ValueError)):
                await owner.execute("service", 7, 0, task, market,
                                    approved=True, observe=True, snapshot=snap)
            self.assertEqual(market.calls, 1)
            self.assertEqual(owner.meter["feedback_n"], 0)
            self.assertFalse(owner.db.execute("SELECT 1 FROM cell_counts").fetchall())
            with owner.host._transaction():
                self.same(owner, PermissionError)
                self.same(owner, ValueError, snap)

        for mode in ("row", "join"):
            self.trial(mode, lambda owner: asyncio.run(check(owner)))

    def expiry(self, cross):
        from host import LEARN

        def check(owner):
            source = token_hex(32)
            stop = int(time.time())+2
            lease = owner.endpoint.grant(source, LEARN, until=stop, approved=True)
            extra = owner.approve(source, lease, LEARN, approved=True)
            owner.grants[token_hex(32)] = (source, lease, extra)
            with owner.host._transaction() as now:
                self.assertLess(now, stop)
                self.same(owner, None)

            def wait():
                time.sleep(max(0, stop-time.time()+0.03))
                self.assertGreaterEqual(int(time.time()), stop)

            if cross:
                with self.assertRaisesRegex(PermissionError, "lease expired during callback"):
                    with owner.host._transaction() as now:
                        self.assertLess(now, stop)
                        self.same(owner, None)
                        wait()
            else:
                wait()
            with owner.host._transaction() as now:
                self.assertGreaterEqual(now, stop)
                self.same(owner, PermissionError)
                self.assertEqual(owner.db.execute("SELECT count(*) FROM leases").fetchone(), (1,))
                self.assertEqual(owner.db.execute("SELECT count(*) FROM cell_approval").fetchone(),
                                 (1,))
            self.assertEqual(owner.meter["feedback_n"], 0)

        self.trial("join", check)

    def test_expiry_before_entry(self):
        self.expiry(False)

    def test_expiry_inside_transaction(self):
        self.expiry(True)


if __name__ == "__main__":
    unittest.main()
