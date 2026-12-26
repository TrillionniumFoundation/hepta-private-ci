import unittest

from .recover import cut, safeguards


class Recovery(unittest.TestCase):
    def test_twice(self):
        costs, trace = cut("input", "combined", "second_staged", True)
        _, reference = cut("ram", "separate", "none", True)
        self.assertEqual(trace, reference)
        self.assertTrue(costs["host_found"])
        self.assertEqual(costs["duplicate"], 1)

    def test_ledger(self):
        local, first = cut("output", "separate", "published")
        remote, second = cut("input", "combined", "published")
        self.assertEqual(first, second)
        self.assertFalse(local["sent"])
        self.assertTrue(remote["sent"])
        self.assertFalse(remote["lower_sent"])

    def test_revoke(self):
        for n in (1, 2):
            self.assertTrue(safeguards("input", "combined", n)["cleared"])
