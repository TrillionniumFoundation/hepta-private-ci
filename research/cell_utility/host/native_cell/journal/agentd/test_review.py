"""Aggregate consistency check without the SDK, Rust compiler or local approvals."""
import json
from pathlib import Path
import unittest


class Review(unittest.TestCase):
    def test_counts(self):
        data = json.loads(Path(__file__).with_name("results.json").read_text())
        self.assertEqual(data["sdk"], "0.28.0")
        case = data["main"]
        self.assertEqual(case["actions"], ["S", "D", "D", "S", "D"])
        self.assertEqual(case["reads"], [2, 1, 2, 1])
        self.assertEqual(case["extra_restart_ticks"], 0)
        self.assertTrue(case["module_reader_withdrawn"] and case["module_source_withdrawn"])
        self.assertTrue(case["old_files_retained"])
        self.assertEqual(set(case["one_example_bytes"]), {"witness", "journal"})
        for key, ticks, reads, refusals in (
                ("main", 6, 6, 0), ("interrupted", 3, 0, 1), ("opposite", 3, 0, 1),
                ("mid_request", 2, 2, 0)):
            m = data[key]["module"]
            self.assertEqual([m.get(k, 0) for k in ("ticks", "recoveries", "refused")],
                             [ticks, reads, refusals])
            self.assertEqual(m["processes"], ticks+reads+refusals)
            self.assertGreater(min(m["sent"], m["received"], m["wall_ns"]), 0)
        for key in ("opposite", "interrupted"):
            self.assertEqual((data[key]["applied"], data[key]["retry_ticks"]), (0, 0))
        self.assertEqual([data["mid_request"][k] for k in ("started", "second", "retry")],
                         [1, 0, 0])


if __name__ == "__main__":
    unittest.main()
