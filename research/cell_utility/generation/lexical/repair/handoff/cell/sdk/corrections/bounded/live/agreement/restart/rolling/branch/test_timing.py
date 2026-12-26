from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from ..direct.fixtures import crash
from ..deadline.custody import owner
from ..host import storage
from .replay import prepare, stamp, audit, duplicate, prior
from .timing import PHASES, ROUTES, recover

BUDGET = 15_000_000_000


class Branches(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.states = prior.reference()

    def fixture(self, stage):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        base = Path(temporary.name)
        root = base/"source"
        root.mkdir()
        _, grant = prepare(root, "cold")
        if stage != "unseen":
            crash(root, grant, stage)
        expected = audit(root, self.states)
        self.assertEqual(expected[0], stage)
        clones, _, _ = duplicate(root, base, self.states, expected)
        return root, grant, clones

    def test_phases(self):
        for stage in PHASES:
            root, grant, clones = self.fixture(stage)
            before = stamp(root)
            for route, clone in clones.items():
                self.assertEqual(stamp(clone), before)
                result = recover(clone, grant, stage, route, BUDGET)
                self.assertTrue(result["seen"])
                self.assertEqual(result["started"], 0 if route == "split" and stage in PHASES[2:] else 3)
                self.assertEqual(audit(clone, self.states), ("done", 8))
            self.assertEqual(stamp(root), before)
            self.assertEqual(stamp(clones["regular"])[0], stamp(clones["split"])[0])

    def test_refuse(self):
        for stage in ("unseen", "consumed"):
            root, grant, clones = self.fixture(stage)
            for route in ROUTES:
                clone = clones[route]
                for wrong in (None, replace(grant, approved=False), replace(grant, command=b"B"),
                              replace(grant, scope=-1), replace(grant, index=31)):
                    result = recover(clone, wrong, stage, route, BUDGET)
                    self.assertEqual(result["outcome"], "refused")
                    self.assertFalse(result["seen"] or result["sent"] or result["started"])
                no_time = recover(clone, grant, stage, route, 0)
                self.assertEqual(no_time["outcome"], "skipped")
                self.assertEqual(stamp(root), stamp(clone))
                with owner(clone):
                    storage.stop(clone, "input", through=1)
                rejected = recover(clone, grant, stage, route, BUDGET)
                self.assertEqual(rejected["outcome"], "refused")
                self.assertFalse(rejected["started"] or rejected["seen"])
