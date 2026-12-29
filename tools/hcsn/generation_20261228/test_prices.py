import json
import unittest

from . import prices


class FixedPrices(unittest.TestCase):
    def test_reprice(self):
        rows = prices.details()
        self.assertEqual(rows,json.loads((prices.ROOT/"prices.json").read_bytes()))
        self.assertEqual(rows["external"]["positive_at_multiplier"],"identical")
        self.assertEqual(rows["compact"]["positive_at_multiplier"],"smaller")
        self.assertEqual(rows["compact_child"]["positive_at_multiplier"],"larger")
        self.assertLess(rows["compact"]["tie_multiplier"],rows["compact_child"]["tie_multiplier"])

    def test_units(self):
        with self.assertRaises(ValueError):
            prices.fixed({}, {}, {"denominator":"1"})
