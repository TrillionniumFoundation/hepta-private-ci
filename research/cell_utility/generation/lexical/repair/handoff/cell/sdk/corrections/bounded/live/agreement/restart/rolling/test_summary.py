import unittest

from .summary import envelope


class Prices(unittest.TestCase):
    def test_exact_intervals(self):
        self.assertEqual(envelope({"a": (2, 3), "b": (3, 1), "c": (4, 1), "d": (3, 1)}),
                         dict(a=dict(minimum="0", maximum="1/2"),
                              b=dict(minimum="1/2", maximum=None), d=dict(minimum="1/2", maximum=None)))
        self.assertEqual(envelope({"a": (0, 1), "b": (2, 0), "c": (1, 1)}),
                         dict(a=dict(minimum="0", maximum="2"), b=dict(minimum="2", maximum=None)))
