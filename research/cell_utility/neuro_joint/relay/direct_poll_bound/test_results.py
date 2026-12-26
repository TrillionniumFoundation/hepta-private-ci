import unittest
from .run import root,lock,DOMAINS
from .report import read


class Bounds(unittest.TestCase):
    def test_inputs(self):
        r = read("results.json")
        self.assertEqual(r["source"],lock())
        self.assertEqual(r["prior"],root(read("../direct_tick_skip/results.json")))

    def test_ranges(self):
        for d in DOMAINS:
            entries = read("results.json")["panels"][d]
            self.assertEqual(len(entries),10)
            for name,item in entries.items():
                if item["states"]["open_after"] is not None:
                    self.assertLessEqual(*item["open_bytes"])
                    self.assertLessEqual(*item["open_polls"])
                    continue
                self.assertLessEqual(item["few"]["polls"],item["cheap"]["polls"])
                self.assertLessEqual(item["cheap"]["total"],item["few"]["total"])
                for row in item["live"].values():
                    self.assertLessEqual(item["few"]["polls"],row["polls"])
                    self.assertLessEqual(item["cheap"]["total"],row["total"])


if __name__=="__main__":
    unittest.main()
