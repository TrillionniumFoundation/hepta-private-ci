import unittest

from ...durable import Refused
from ..sole import recover
from .recover import fault_cases, inconsistent, ERRORS
from .start import check, CASES


class Startup(unittest.TestCase):
    def test_gate(self):
        self.assertEqual(check(2, 1, 7, 8, 9, 20, 19), (1, 1, 1))
        for h, c, a, r in ((1, 7, 8, 9), (2, 7, 9, 9), (2, 7, 7, 9), (0, 7, 7, 7)):
            with self.assertRaises(Refused):
                check(h, 1, c, a, r, 20, 19)

    def test_recover(self):
        _, reference = recover.cut("sole", "none", True)
        for stats in fault_cases("second_staged", CASES, reference).values():
            self.assertEqual(stats["ready_bytes"], 78)
            self.assertEqual(stats["duplicate"], 1)
            self.assertTrue(stats["blocked"])

    def test_refuse(self):
        checks = {k: ERRORS[k] for k in ("reader", "gap", "lost_ack")}
        row = inconsistent(("once_parallel",), checks)["once_parallel"]
        self.assertTrue(all(row["refused"].values()))
        self.assertTrue(all(row["stopped"].values()))
