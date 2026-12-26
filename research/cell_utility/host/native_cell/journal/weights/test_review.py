"""Independent finite comparison and accounting from the public aggregate."""
from collections import Counter
from itertools import product
import json
from pathlib import Path
import unittest


class Aggregate(unittest.TestCase):
    def test_exhaustive(self):
        data = json.loads(Path(__file__).with_name("results.json").read_text())
        self.assertEqual(data["sdk"], "0.28.0")
        for background in ("S", "D"):
            for arm, row in data["arms"][background].items():
                expected = Counter()
                for assigned in product(("S", "D"), repeat=3):
                    n = assigned.count("D")
                    for i, truth in enumerate((background, *assigned)):
                        selected = ("S", *assigned)[i]
                        if arm == "frozen":
                            selected = "S"
                        elif arm == "fixed_d":
                            selected = "D"
                        elif arm == "pooled" or (arm == "unprotected" and i == 0):
                            selected = "D" if n >= 2 else "S"
                        else:
                            self.assertIn(arm, ("protected", "table", "partitioned", "unprotected"))
                        error = int(selected != truth)
                        expected.update(tasks=1, reads=1+error, completed=1, one=1-error,
                                        taught_miss=error*int(i > 0), background_miss=error*int(i == 0))
                self.assertEqual(dict(expected), {k: row[k] for k in expected})
            self.assertEqual(len(data["arms"][background]), 7)
        lifecycle = data["lifecycle"]
        self.assertEqual(lifecycle["reads"], [2, 1, 2, 1])
        self.assertEqual(lifecycle["words_changed_once"], 1)
        self.assertEqual(lifecycle["swapped_or_invalid_rejected"], 4)
        self.assertTrue(lifecycle["retained_byte_equal"] and lifecycle["restart_matches"])
        m = data["totals"]
        self.assertEqual([m["teaching"][i] for i in ("tasks", "calls")], [24, 36])
        self.assertEqual(m["prepare"]["weights_bytes"], 8*56)
        self.assertEqual(m["prepare"]["changed_words"], 12)
        self.assertEqual(m["prepare"]["unprotected_changed_zero_action"], 4)
        self.assertEqual(m["prepare"]["unprotected_changed_zero_output"], 7)
        self.assertEqual(m["restart_native"]["read_processes"], 32)
        self.assertEqual(m["pooled"]["inferred"], 8*7)
        self.assertEqual(m["partitioned"]["inferred"], 8*10)
        for group, count in {"edit": 24, "validate": 128, "joint": 8, "unprotected": 8,
                             "read": 64, "unprotected_read": 64, "frozen_read": 64}.items():
            self.assertEqual(m["weights_native"][group+"_processes"], count)


if __name__ == "__main__":
    unittest.main()
