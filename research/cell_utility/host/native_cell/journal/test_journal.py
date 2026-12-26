"""Synthetic-only tests. Set both worker paths for the integration test group."""
from collections import Counter
import asyncio
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from .bridge import advance, majority, one_vote
from .execute import lifecycle


class Algebra(unittest.TestCase):
    def test_vote(self):
        self.assertEqual(majority(""), "S")
        self.assertEqual(majority("DS"), "S")
        self.assertEqual(majority("DSD"), "D")
        self.assertEqual(one_vote("[[0,1],[0,1],[0,0],[1,0],[0,0]]"), "D")
        with self.assertRaises(ValueError):
            one_vote("[[0,1],[1,0],[0,0],[1,0],[0,0]]")


@unittest.skipUnless(os.getenv("HEPTA_JOURNAL_BIN") and os.getenv("HEPTA_CELL_BIN"),
                     "set both native worker paths")
class Journal(unittest.TestCase):
    def setUp(self):
        self.worker = Path(os.environ["HEPTA_CELL_BIN"]).resolve()
        self.cell = Path(os.environ["HEPTA_JOURNAL_BIN"]).resolve()
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)
        self.meter = Counter()

    def run_cell(self, votes, mode="Advance", generation="c"*64):
        return advance(self.cell, self.path/"native", generation, votes, self.meter, mode=mode)

    def test_restart_and_bounded_prefix(self):
        self.assertEqual(self.run_cell("")["decision"], "S")
        stream = "DSSDDSSSDDDDSDSD"
        for n in range(1, len(stream)+1):
            result = self.run_cell(stream[:n])
            self.assertEqual(result["decision"], majority(stream[:n]))
            self.assertEqual(result["calls"], 2)
        for other in [stream[:-1], "S"+stream[1:], stream+"D"]:
            with self.assertRaises(subprocess.CalledProcessError):
                self.run_cell(other)
        with self.assertRaises(subprocess.CalledProcessError):
            self.run_cell(stream, generation="d"*64)
        self.assertEqual(self.run_cell(stream, "ReplayOnly")["calls"], 0)

    def test_no_implicit_compute_or_pending_retry(self):
        self.run_cell("")
        for mode in ["ReplayOnly", "StopAfterAdmission", "Advance", "ReplayOnly"]:
            with self.assertRaises(subprocess.CalledProcessError):
                self.run_cell("S", mode)

    def test_sdk(self):
        from host.native_cell.exercise import offline
        with offline():
            result = asyncio.run(lifecycle(self.path, self.worker, self.cell))
        self.assertEqual(result["actions"], ["S", "D", "D", "S", "D"])
        self.assertEqual(result["reads"], [2, 1, 2, 1])
        self.assertEqual(result["accepted_training"], 3)
        self.assertTrue(result["old_files_retained"])


if __name__ == "__main__":
    unittest.main()
