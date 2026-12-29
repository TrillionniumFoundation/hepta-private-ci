"""Local cross-checks. Only the dedicated Rust run is counted as a coordinator test."""
import json
from fractions import Fraction as F
import unittest
import numpy as np
import history as h
import run_history as runner


class Checks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data, cls.local = h.assemble()

    def test_bind(self):
        raw, output = runner.inputs()
        self.assertEqual(output, self.local)
        self.assertEqual(bytes.fromhex(raw["history.hex"].decode()), self.data)
        for bad in (self.data[:-1], self.data+b"\0", bytes([self.data[0]^1])+self.data[1:],
                    self.data[:-4]+bytes([self.data[-4]^1])+self.data[-3:]):
            with self.assertRaises(ValueError):
                h.need(h.sha(bad) == self.local["data_sha256"], "history identity")

    def test_one_miss_shared(self):
        cases = self.local["transfer"]["models"].values()
        self.assertEqual([case["newly_missed_indices"] for case in cases], [[150]]*3)
        for case in cases:
            self.assertTrue(case["primary"]["rejected_by_misses_only"])
            self.assertEqual(case["primary"]["rescued"], 0)
            self.assertEqual(case["diagnostic"]["added_misses"], 0)
        other = self.local["risk"]["models"]["0.1B"]
        self.assertEqual(other["newly_missed_indices"], [170, 594, 1491, 1662, 1959])
        self.assertEqual(other["primary"]["worsened_repos"], 4)
        self.assertLess(other["primary"]["brier"][0], other["primary"]["brier"][1])

    def test_neutral_totals_can_hide_harm(self):
        # A general reason for checking the paired set as well as the total.
        old = np.array([True, False])
        new = np.array([False, True])
        self.assertEqual(int(old.sum()), int(new.sum()))
        self.assertEqual(int((old & ~new).sum()), 1)

    def test_strict_and_nonstrict_thresholds(self):
        self.assertFalse(h.alerts(F(1, 2), 1))
        self.assertTrue(h.alerts(F(5, 6), 5))
        prior = lambda x: F(3, 4)*x+F(9, 40)
        for i in range(901):
            x = F(i, 900)
            dropped = [h.alerts(x, k) and not h.alerts(prior(x), k) for k in [1, 5]]
            self.assertEqual(dropped, [F(11, 30) <= x < F(1, 2), F(73, 90) < x <= F(5, 6)])
        with self.assertRaises(ValueError):
            h.alerts(0.5, 2)

    def test_archived_rust_record(self):
        p = h.HERE/"RESULTS.json"
        record = json.loads(p.read_bytes())["record"]
        full = "test history_veto ... "+"\n".join(record["lines"]+[record["summary"], "ok", record["result"]])
        self.assertEqual(runner.parse(full, self.local), record)
        for before, after in (("fn=6,7", "fn=6,6"), ("next_use=0", "next_use=1"),
                              ("NoUpdate", "Qualified"), ("0 failed", "1 failed"),
                              ("width=2560", "width=2048"), ("brier=0.", "brier=1.")):
            with self.assertRaises(ValueError):
                runner.parse(full.replace(before, after), self.local)


if __name__ == "__main__":
    unittest.main()
