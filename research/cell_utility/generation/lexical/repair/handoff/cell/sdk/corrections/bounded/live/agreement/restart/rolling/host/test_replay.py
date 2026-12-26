import unittest

from ..replay import toy
from .replay import execute


class Accounting(unittest.TestCase):
    def test_returns(self):
        baseline = None
        for factor, mode in enumerate(("ram", "input", "output")):
            row, trace = execute(toy(), mode, "combined", (4, 7))
            if baseline is None:
                baseline = trace
            self.assertEqual(baseline, trace)
            self.assertEqual(row["work"]["host"]["transactions"], factor*row["inputs"])
            self.assertEqual(row["work"]["host"]["retry_sent"], 0 if mode == "output" else 10)
            self.assertEqual(row["host_source_retry_bytes"], 10 if mode == "ram" else 0)
