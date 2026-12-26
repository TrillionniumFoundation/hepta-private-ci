from collections import Counter
import asyncio
import os
from pathlib import Path
import tempfile
import unittest

from .codec import COLD, Program, Stamp, pack, words


class Layout(unittest.TestCase):
    def test_layout(self):
        self.assertEqual(len(COLD), 56)
        self.assertEqual(words(COLD), (0, 0, 0, -1024))
        for broken in (COLD[1:], COLD[:-1], COLD[:24]+b"xx"+COLD[26:]):
            with self.assertRaises(ValueError):
                words(broken)


@unittest.skipUnless(os.getenv("HEPTA_MEMORY_HEAD"), "export native memory head")
class Native(unittest.TestCase):
    def test_parameter_interference(self):
        program = Program(os.environ["HEPTA_MEMORY_HEAD"])
        expected = [(True, (2048, 0, 0, -1024), "SDSS"), (False, (1024, 0, 0, 0), "DDDD")]
        for protect, output, actions in expected:
            weights = program.edit(COLD, [(1, 1)], protect=protect, group="edit")
            self.assertEqual(words(weights), output)
            artifact = pack(Stamp(1, "a"*64), weights)
            self.assertEqual("".join(program.read(artifact, i, group="read") for i in range(4)),
                             actions)


@unittest.skipUnless(all(os.getenv(k) for k in
                         ("HEPTA_CELL_BIN", "HEPTA_JOURNAL_BIN", "HEPTA_MEMORY_HEAD")),
                     "export all three local workers")
class Workflow(unittest.TestCase):
    def test_access_and_pairing(self):
        from host.native_cell.exercise import offline
        from .lifecycle import checks
        from .panel import ARMS, world
        args = [Path(os.environ[k]) for k in
                ("HEPTA_CELL_BIN", "HEPTA_JOURNAL_BIN", "HEPTA_MEMORY_HEAD")]
        with tempfile.TemporaryDirectory() as tmp, offline():
            workflow = asyncio.run(checks(Path(tmp), *args))
            self.assertEqual(workflow["reads"], [2, 1, 2, 1])
            self.assertEqual(workflow["swapped_or_invalid_rejected"], 4)
            totals = {k: Counter() for k in ("teaching", "teacher_native", "weights_native",
                      "restart", "restart_native", "prepare", "pooled", "partitioned")}
            stats = {s: {k: Counter() for k in ARMS} for s in ("S", "D")}
            asyncio.run(world(Path(tmp), *args, ("D", "D", "S"), totals, stats))
            self.assertEqual(stats["S"]["protected"]["reads"], 4)
            self.assertEqual(stats["S"]["unprotected"]["reads"], 5)
            self.assertEqual(stats["D"]["protected"]["reads"], 5)
            self.assertEqual(stats["D"]["unprotected"]["reads"], 4)
            self.assertEqual(totals["teaching"]["calls"], 5)


if __name__ == "__main__":
    unittest.main()
