"""Independent aggregate checks for state reconstruction and real exits."""
from pathlib import Path
import json
import unittest

HERE = Path(__file__).parent


def read(name):
    return json.loads((HERE/name).read_text())


def work(s):
    if not isinstance(s, dict):
        return s
    return {k: work(v) for k, v in s.items() if not k.endswith("_ns") and k != "ns"}


class Aggregate(unittest.TestCase):
    def test_recovered(self):
        r = read("results.json")
        expected = work(read("../interrupt/results.json")["arms"]["resume"])
        self.assertEqual(work(r["arms"]["live"]), expected)
        current = work(r["arms"]["restored"])
        m = current["native"]
        for key in ("restored", "approval_new", "raw_new"):
            self.assertEqual(m.pop(key), 60)
        self.assertGreater(m.pop("memory_bytes"), 0)
        self.assertEqual(current, expected)
        self.assertEqual(r["scope"], dict(rejected_invocation=1, rejected_scope=1, rejected_repeat=1))
        for case, row in r["controls"].items():
            self.assertEqual(row["agent"]["blocked"], 1)
            self.assertEqual(row["agent"].get("learned", 0), 0)
            self.assertEqual(row["agent"].get("actual", 0),
                             dict(deny=0, withdraw=1, terminal=2, incomplete=2)[case])

    def test_restarts(self):
        panel = read("crashes.json")["stages"]
        stages = ("approved", "reserved", "effect", "ack", "learned", "credited")
        self.assertEqual(set(panel), {*stages, "decline"})
        for outcome, rows in panel.items():
            self.assertEqual([r["exit"] for r in rows], [73, 0, 0])
            for i, row in enumerate(rows):
                c = row["counts"]
                self.assertEqual(c["launch"], i+1)
                self.assertEqual(c["asked"], 1+int(i > 0 and outcome in ("approved", "decline")))
                self.assertEqual(c["approvals"], 1+int(i > 0 and outcome == "approved"))
                self.assertEqual(c["declined"], int(i > 0 and outcome == "decline"))
                reached = stages.index(outcome) if outcome in stages else 0
                if outcome == "approved" and i > 0:
                    reached = 5
                for k, n in (("reserved", 1), ("actual", 2), ("ack", 3), ("learned", 4),
                             ("done", 5), ("credit", 5)):
                    self.assertEqual(c[k], int(reached >= n), (outcome, i, k))
                self.assertGreater(c["files"], 0)
        # Same observable progress but opposite effective tool event.
        for i in range(3):
            a, b = [panel[k][i]["counts"] for k in ("reserved", "effect")]
            for key in ("asked", "approvals", "reserved", "ack", "credit", "skipped"):
                self.assertEqual(a[key], b[key])
            self.assertEqual((a["actual"], b["actual"]), (0, 1))


if __name__ == "__main__":
    unittest.main()
