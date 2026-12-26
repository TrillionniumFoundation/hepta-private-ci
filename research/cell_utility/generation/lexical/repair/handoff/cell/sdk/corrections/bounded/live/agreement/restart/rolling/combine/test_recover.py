import unittest

from ..pages.layout import page
from .recover import cut


class Recovery(unittest.TestCase):
    def test_two_queries(self):
        with page(512):
            first, a = cut("combined", "first_ack", True)
            second, b = cut("combined", "second_staged", True)
            self.assertEqual(a, b)
            self.assertEqual((first["duplicate"], second["duplicate"]), (0, 1))
            self.assertEqual((first["reused"], second["reused"]), (2, 2))

    def test_snapshot(self):
        with page(4096):
            old, a = cut("separate", "before_commit", False)
            new, b = cut("combined", "before_commit", False)
            self.assertEqual(a, b)
            self.assertEqual((old["duplicate"], new["duplicate"]), (0, 1))
