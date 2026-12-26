import unittest

from ..replay import toy
from .replay import evaluate
from .start import CASES


class Pairing(unittest.TestCase):
    def test_launch(self):
        result = evaluate(toy(), 0, (4, 9), 1)
        self.assertEqual(result["stream"]["events"], 9)
        for row in result["paired"]:
            self.assertEqual(set(row["costs"]), set(CASES))
            for case, obs in row["costs"].items():
                self.assertGreater(obs["elapsed_ns"], obs["ready_ns"])
                self.assertEqual(obs["ready_bytes"], 78)
                self.assertEqual(obs["new_transactions"], 2+int(row["point"] == 9))
                self.assertEqual(obs["extra_check_ns"] == 0, case.startswith("once"))
