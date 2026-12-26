import unittest

from .recover import cut, safeguards, stop_test


class Recovery(unittest.TestCase):
    def test_prefix(self):
        original, baseline = cut("duplicate", "first_ack", True)
        first, a = cut("sole", "first_ack", True)
        second, b = cut("sole", "second_staged", True)
        self.assertEqual(a, baseline)
        self.assertEqual(b, baseline)
        self.assertEqual(original["unfinished"], 1)
        self.assertEqual(first["prefix"], (1, 1, 0))
        self.assertEqual(second["prefix"], (1, 1, 1))

    def test_missing(self):
        self.assertTrue(all(safeguards().values()))

    def test_stop(self):
        self.assertTrue(stop_test("reader"))
