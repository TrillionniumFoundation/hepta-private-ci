"""Reconcile all task stages with the earlier opaque-service witness."""
import json
from pathlib import Path
import unittest

BASE = Path(__file__).parent


def read(name="results.json"):
    return json.loads((BASE/name).read_text())


class Audit(unittest.TestCase):
    def test_all_conditions(self):
        panel = read()["panel"]
        expected = {
            # actual operation, accepted outcome, still held evidence, credited, active, tool requests
            "approved": (1, 1, 1, 1, 1, 2),
            "reserved": (1, 1, 1, 1, 1, 2),
            "effect": (1, 1, 0, 0, 0, 1),
            "ack": (1, 1, 0, 0, 0, 1),
            "learned": (1, 1, 1, 1, 1, 1),
            "credited": (1, 1, 1, 1, 1, 1),
            "decline": (0, 0, 0, 0, 0, 2),
            "forbidden_empty": (0, 0, 0, 0, 0, 1),
            "forbidden_done": (1, 0, 0, 0, 0, 1),
            "unknown_empty": (0, 0, 0, 0, 0, 1),
            "unknown_done": (1, 0, 0, 0, 0, 1),
            "disable_lookup": (1, 0, 0, 0, 0, 1),
            "disable_during": (1, 1, 1, 0, 0, 1),
            "disable_late": (1, 1, 1, 1, 0, 1),
            "live": (1, 1, 0, 1, 0, 1),
        }
        self.assertEqual(set(panel), set(expected))
        for key, entry in panel.items():
            stages = entry["rows"]
            self.assertEqual([r["exit"] for r in stages], [0 if key == "live" else 73, 0, 0])
            self.assertEqual([r["counts"]["launch"] for r in stages], [1, 2, 3])
            for row in stages[1:]:
                counts = row["counts"]
                fields = ("actual", "ack", "evidence", "credited", "active", "asked")
                self.assertEqual(tuple(counts[k] for k in fields), expected[key], key)
                self.assertEqual(counts["evidence"], counts["learned"])
            for op, values in entry["fees"].items():
                self.assertEqual(values["sent"], 2*values["n"])
                lost = key in ("effect", "unknown_done", "forbidden_done", "disable_lookup")
                omitted = int(lost and op == "action")
                self.assertEqual(values["received"], 2*(values["n"]-omitted))
            if key.startswith("forbidden"):
                self.assertNotIn("query", entry["fees"])

    def test_missing_information(self):
        panel = read()["panel"]
        old = read("../restore/crashes.json")["stages"]
        self.assertEqual(old["reserved"][-1]["counts"]["actual"], 0)
        self.assertEqual(old["effect"][-1]["counts"]["ack"], 0)
        self.assertEqual(old["learned"][-1]["counts"]["credit"], 0)
        for key in ("approved", "reserved", "effect", "ack", "learned", "credited"):
            start = panel[key]["rows"][0]["counts"]
            before = old[key][0]["counts"]
            for k in ("approvals", "actual", "ack", "learned", "done"):
                self.assertEqual(start[k], before[k])
            self.assertEqual(start["credited"], before["credit"])
        for reason in ("forbidden", "unknown"):
            for i in range(3):
                empty, done = [panel[reason+"_"+suffix]["rows"][i]["counts"]
                               for suffix in ("empty", "done")]
                observed = ("launch", "asked", "approvals", "execute", "attempt", "ack", "lookup",
                            "use", "clear", "declined", "credited", "active")
                self.assertTrue(all(empty[k] == done[k] for k in observed))
                self.assertEqual((empty["actual"], done["actual"]), (0, 1))


if __name__ == "__main__":
    unittest.main()
