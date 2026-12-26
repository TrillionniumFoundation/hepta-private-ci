"""Two independent approvals in a closed, explicitly authorized simulation."""
import asyncio
import os
from pathlib import Path
from secrets import token_hex
from tempfile import TemporaryDirectory
import unittest

ENV = ("HEPTA_CELL_BIN", "HEPTA_REBIND_HEAD")


@unittest.skipUnless(all(os.environ.get(k) for k in ENV), "two local programs")
class Rebinding(unittest.TestCase):
    def trial(self, permit):
        from host.native_cell.exercise import offline
        from .......execute import Fixture
        from ..ledger import opened
        from .incremental import Paired
        from .port import group
        from .run import stale, summary

        async def scenario(owner, workers, meters):
            builder = Paired(0)
            normal = meters["execution"]
            before, kind = builder.compile(owner, workers, normal)
            self.assertEqual(kind, "first")
            grants = []
            for i in range(2):
                action = workers.read(owner, before, 7, normal)
                self.assertEqual(action, i)
                workers.retire(owner, before, normal, permit_hold=permit)
                if not permit:
                    self.assertIsNone(workers.jobs[-1].held)
                    self.assertIsNone(workers.jobs[-1].process)
                with self.assertRaisesRegex(ValueError, "current registration"):
                    workers.read(owner, before, 7, normal)
                task = token_hex(32)
                grants.append(task)
                got = await owner.execute("service", 7, action, task, Fixture("D"), approved=True,
                                          observe=True, snapshot=before)
                self.assertEqual(got, (2-i, 1))
                stale(owner, before)
                new, kind = builder.compile(owner, workers, normal)
                self.assertEqual(kind, ("changed", "same")[i] if permit else "fresh")
                self.assertEqual(before.bundle.weights == new.bundle.weights, i == 1)
                self.assertNotEqual(before.bundle.stamp.source, new.bundle.stamp.source)
                self.assertNotEqual(before.bundle.pin, new.bundle.pin)
                before = new
            self.assertEqual(normal["host"]["same" if permit else "fresh"]["reuse"], 1)
            if permit:
                self.assertEqual(normal["bind"]["same"]["cached"], 1)
                self.assertEqual(normal["bind"]["same"]["raw"], 0)
                self.assertEqual(normal["full"]["same"]["raw"], 986)
                self.assertLess(normal["bind"]["same"]["sent"], normal["full"]["same"]["sent"])
            else:
                self.assertEqual(normal["bind"]["fresh"]["raw"], 1972)
                self.assertEqual(normal["bind"]["start"]["n"], 3)
            final = meters["withdrawal"]
            for i, task in enumerate(grants):
                workers.retire(owner, before, final, permit_hold=permit)
                builder.incremental.clear()
                owner.retract(task)
                stale(owner, before)
                new, kind = builder.compile(owner, workers, final, withdrawal=True)
                self.assertEqual(kind, ("same", "changed")[i] if permit else "fresh")
                self.assertEqual(before.bundle.weights == new.bundle.weights, i == 0)
                self.assertNotEqual(before.bundle.pin, new.bundle.pin)
                self.assertNotEqual(before.bundle.stamp.source, new.bundle.stamp.source)
                action = workers.read(owner, new, 7, final)
                self.assertEqual(action, 1-i)
                denied = Fixture("S")
                with self.assertRaisesRegex(ValueError, "task already reserved"):
                    await owner.execute("service", 7, action, task, denied, approved=True,
                                        observe=True, snapshot=new)
                self.assertFalse(denied.actual)
                before = new
            self.assertEqual(before.count, 0)
            self.assertEqual(owner.meter["feedback_n"], 2)

        paths = tuple(Path(os.environ[k]) for k in ENV)
        stats = summary()
        with TemporaryDirectory() as tmp, offline(), opened(Path(tmp), *paths, "vote") as owner:
            with group(paths[1], 0, stats["shutdown"]) as workers:
                asyncio.run(scenario(owner, workers, stats))

    def test_hold(self):
        self.trial(True)

    def test_forbidden_hold(self):
        self.trial(False)


if __name__ == "__main__":
    unittest.main()
