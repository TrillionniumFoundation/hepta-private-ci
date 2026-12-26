import unittest

from .layout import page
from .replay import stress


class MultiPage(unittest.TestCase):
    def test_recover(self):
        with page(512):
            small, trace = stress(512, "delta")
        with page(4096):
            large, expected = stress(4096, "existing")
        self.assertEqual(trace, expected)
        self.assertEqual(small["duplicate"], 1)
        self.assertGreater(small["overflow"]["reader"], 0)
        self.assertGreater(large["overflow"]["reader"], 0)
