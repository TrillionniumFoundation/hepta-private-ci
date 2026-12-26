import asyncio
from pathlib import Path
import os
from tempfile import TemporaryDirectory
import unittest

from .client import ARMS, Client
from .responder import S, D


class Closed(unittest.TestCase):
    def test_not_authorized(self):
        for arm in (*ARMS, "cold"):
            reached = []

            def forbidden(*args):
                reached.append(args)
                raise AssertionError("should not run")

            with self.assertRaises(ValueError):
                asyncio.run(Client(None, arm, {}, forbidden).execute(7, forbidden, forbidden))
            self.assertFalse(reached)

    def test_two_masks(self):
        from .proof import decision
        worlds = [(7, 0, "any"), (7, 0, "parity"), (56, 0, "any"), (56, 0, "parity")]
        findings = decision(worlds, [False, True, False, True], [3, 24], 2)
        self.assertEqual(findings, dict(depth=2, first=3, example_s_first_reads=9,
                                       example_lessons=7))

    def test_reference(self):
        from host.native_cell.owner import independent
        self.assertEqual(S, independent([1, 0]))
        self.assertEqual(D, independent([1, 1, 0]))


ENV = ("HEPTA_CELL_BIN", "HEPTA_REBIND_HEAD")


@unittest.skipUnless(all(os.environ.get(k) for k in ENV), "native workers unavailable")
class Replay(unittest.TestCase):
    def test_all_stages(self):
        from host.native_cell.exercise import offline
        from .run import one, audit
        paths = tuple(Path(os.environ[k]) for k in ENV)
        positions = (1, 5, 6, 10, 11, 15, 16, 20, 21, 25, 26, 33, 34)
        with offline():
            for world in ((7, 0, "any"), (7, 1, "any")):
                for arm in ARMS:
                    with TemporaryDirectory() as tmp:
                        data, records = asyncio.run(one(Path(tmp), paths, world, arm, True,
                                                        positions))
                    audit(world, arm, True, records, data, positions)
                    events = data["events"]
                    self.assertEqual((events["withdrawn"], events["denied"], events["allowed"]),
                                     (1, 5, 5))
                    if arm == "late":
                        self.assertEqual(set(data["frames"])-{"initial", "handoff"}, set())


if __name__ == "__main__":
    unittest.main()
