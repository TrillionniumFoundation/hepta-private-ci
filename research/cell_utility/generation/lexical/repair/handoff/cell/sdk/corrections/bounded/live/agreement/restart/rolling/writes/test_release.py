import unittest

from .summary import summary, load


class Prices(unittest.TestCase):
    def test_fixed_statistics(self):
        observed = summary()
        self.assertEqual(load("summary.json"), observed)
        actual = load("results.json")["control"]
        self.assertGreater(actual["transaction"]["wchar"], 0)
        self.assertEqual(actual["read_only"]["wchar"], 0)
        for case in observed["states"].values():
            self.assertGreater(case["written"], 0)
            self.assertEqual(case["reader"]["transactions"], 6666)
