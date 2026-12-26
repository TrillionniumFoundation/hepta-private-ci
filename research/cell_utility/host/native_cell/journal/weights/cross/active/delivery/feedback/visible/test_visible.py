"""Small approval tests, separate from the measured finite panel."""
import asyncio
from collections import Counter
import os
from pathlib import Path
import unittest

from .approval import approvals


class OptIn(unittest.TestCase):
    def test_scope(self):
        for method in ("prior", "direct", "peer"):
            with self.assertRaisesRegex(ValueError, "no local scope"):
                with approvals(method, Counter()):
                    self.fail("must refuse")
        with approvals("direct", Counter(), permit=True) as ask:
            self.assertTrue(ask("serve", 1))
        with self.assertRaisesRegex(ValueError, "no active approval"):
            ask("serve", 1)


ENV = ("HEPTA_CELL_BIN", "HEPTA_REBIND_HEAD")


@unittest.skipUnless(all(os.environ.get(k) for k in ENV), "two local programs")
class Flow(unittest.TestCase):
    def trial(self, exercise):
        from host.native_cell.exercise import offline
        binaries = tuple(Path(os.environ[k]) for k in ENV)
        with offline():
            return asyncio.run(exercise(binaries))

    def test_repeat(self):
        from .run import positive
        stats = self.trial(lambda paths: positive(paths, "direct", "D"))
        self.assertEqual(stats["service"]["first_reads"], 2)
        self.assertEqual(stats["service"]["repeat_reads"], 1)
        self.assertEqual(stats["agent"]["items"], 8)
        self.assertEqual(stats["agent"]["learned"], 2)

    def test_no_action(self):
        from .run import negative
        stats = self.trial(lambda paths: negative(paths, "peer", "tool", 1, "deny"))
        self.assertEqual(stats["counts"]["callbacks"], 0)
        self.assertEqual(stats["counts"]["actual"], 0)

    def test_completed_and_withdrawn(self):
        from .run import negative
        stats = self.trial(lambda paths: negative(paths, "direct", "terminal", 1, "current"))
        self.assertEqual(stats["counts"]["served"], 1)
        self.assertEqual(stats["counts"]["items"], 5)
        self.assertEqual(stats["counts"]["learned"], 0)
        self.assertEqual(stats["counts"]["invalidated"], 1)


if __name__ == "__main__":
    unittest.main()
