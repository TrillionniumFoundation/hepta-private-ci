import asyncio
import os
import tempfile
import unittest

from host.native_cell.exercise import offline
from .replay import evaluate


@unittest.skipUnless(os.environ.get("SWITCH_SYNTHETIC_TEST") == "1", "explicit synthetic SDK test")
class Synthetic(unittest.TestCase):
    def test_real_runner_and_native(self):
        teacher = dict(gpt=((), (1,))*8, claude=((1, 2, 1),)*8)
        groups = [[[(2,), (), (1,), (2, 1)]], [[(1,)]], [[]]]
        binary = os.environ["HEPTA_CELL_BIN"]
        tempfile.gettempdir()
        with offline():
            result = asyncio.run(evaluate("airline", binary, teacher, groups))
        sample = result["primary"]["sample"]
        self.assertEqual(sample["served"], 1)
        self.assertEqual(sample["events"], 6)
        self.assertEqual(sample["deliveries"], 11)
        self.assertEqual(sample["removed_prefix"], 3)
        self.assertTrue(result["controls"]["evidence"]["pending_cancelled"])
