import unittest

from ..pages.layout import page
from .recover import double
from .replay import execute


class Pairing(unittest.TestCase):
    def test_double(self):
        with page(512):
            separate, a = execute(double(), "separate")
            combined, b = execute(double(), "combined")
        self.assertEqual(a, b)
        self.assertEqual(separate["groups"]["M2"]["tx"], 4)
        self.assertEqual(combined["groups"]["M2"]["tx"], 3)
        for key, row in separate["groups"].items():
            self.assertEqual(row["count"], combined["groups"][key]["count"])
            self.assertEqual(row["logical"], combined["groups"][key]["logical"])
            self.assertEqual(row["tx"]-combined["groups"][key]["tx"], row["count"])
