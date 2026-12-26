"""No external service or SDK state storage in this exercise."""
import asyncio
import os
from pathlib import Path
import unittest

ENV = ("HEPTA_CELL_BIN", "HEPTA_REBIND_HEAD")


@unittest.skipUnless(all(os.environ.get(k) for k in ENV), "requires two local programs")
class Reconstruction(unittest.TestCase):
    def paths(self):
        return tuple(Path(os.environ[k]) for k in ENV)

    def test_distinct(self):
        from host.native_cell.exercise import offline
        from .run import distinct
        with offline():
            self.assertEqual(sum(distinct().values()), 3)

    def test_roundtrip(self):
        from host.native_cell.exercise import offline
        from .run import recovered
        paths = self.paths()
        with offline():
            data = asyncio.run(recovered(paths, "D"))
        self.assertEqual(data["native"]["restored"], 3)
        self.assertEqual(data["native"]["approval_new"], 3)
        self.assertEqual(data["agent"]["learned"], 2)

    def test_declined(self):
        from host.native_cell.exercise import offline
        from .run import control
        paths = self.paths()
        with offline():
            data = asyncio.run(control(paths, "deny"))
        self.assertEqual(data["agent"]["learned"], 0)
        self.assertEqual(data["agent"]["actual"], 0)

    def test_unknown(self):
        from .crash import lifecycle
        rows = lifecycle(self.paths(), "effect", "allow")
        self.assertEqual([r["exit"] for r in rows], [73, 0, 0])
        for row in rows:
            self.assertEqual(row["counts"]["actual"], 1)
            self.assertEqual(row["counts"]["ack"], 0)
            self.assertEqual(row["counts"]["learned"], 0)


if __name__ == "__main__":
    unittest.main()
