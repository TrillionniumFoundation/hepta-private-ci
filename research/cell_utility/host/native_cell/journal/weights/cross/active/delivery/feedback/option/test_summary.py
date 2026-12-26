"""Check both price derivations against complete aggregate SDK/service receipts."""
from pathlib import Path
import json
import unittest

from .audit import analyze


BASE = Path(__file__).parent


def load(name):
    return json.loads((BASE/name).read_text())


class Audit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.analysis = load("audit.json")
        cls.theory = load("planner.json")
        cls.actual = load("results.json")

    def test_recompute(self):
        self.assertEqual(analyze(), self.analysis)
        for t, rows in self.analysis["prices"].items():
            target = 120*(19+int(t))
            for schedule, independent in rows.items():
                rec = self.theory[t][schedule]
                self.assertEqual(independent["fixed_input"], rec["fixed"])
                for arm, values in rec["values"].items():
                    self.assertEqual(independent[arm]+target, values["all_reads"])
                    self.assertEqual(values["teaching_reads"]+values["service_misses"],
                                     independent[arm])
                self.assertEqual(independent["option_reads"],
                                 rec["values"]["option"]["teaching_reads"])
                self.assertEqual(independent["option_tasks"],
                                 rec["values"]["option"]["questions"])

    def test_costs(self):
        for arm, actual in self.actual["arms"].items():
            mode = "option" if arm == "hand" else arm
            for t in ("1", "2"):
                target = 120*(19+int(t))
                item = actual[t]
                lesson, service = item["lesson"], item["service"]
                costs = self.theory[t]["early"]["values"][mode]
                self.assertEqual(service["tasks"], target)
                self.assertEqual(service["confirmed"], 360)
                self.assertEqual(service["reads"], target+service["repeat"])
                self.assertEqual(service["repeat"], costs["service_misses"])
                self.assertEqual(lesson.get("tasks", 0), costs["questions"])
                self.assertEqual(lesson.get("reads", 0), costs["teaching_reads"])
                self.assertEqual(lesson.get("repeat", 0), costs["teaching_reads"]-costs["questions"])
                self.assertEqual(service["reads"]+lesson.get("reads", 0), costs["all_reads"])
                self.assertEqual(item["feedback"]["feedback_n"], 360+costs["questions"])
                self.assertEqual(item["checks"]["empty"], 120)
                self.assertEqual(item["checks"]["publications"], 480+costs["questions"])
                if t == "1":
                    self.assertEqual(item["checks"]["revoked"], 360+costs["questions"])
                    self.assertEqual(item["checks"]["claims"], target+costs["questions"])
                    self.assertEqual(item["checks"]["stale"], 120)
                if arm == "hand":
                    self.assertFalse(item["execution"])
                else:
                    runs = item["execution"]["bind"]
                    self.assertEqual(runs["predict"]["n"], target)
                    self.assertEqual(runs["install"]["n"], 480+costs["questions"])
                if mode == "option":
                    check = self.analysis["prices"][t]["early"]
                    self.assertEqual(item["when"], check["when"])
                    self.assertEqual(item["questions"], check["questions"])

    def test_pairs(self):
        for pair, counts in self.analysis["gains"].items():
            actual = self.actual["pairs"][pair]
            self.assertEqual(counts, actual["gains"])
            self.assertEqual(sum(counts.values()), 120)
            self.assertEqual(sum(int(x)*n for x, n in counts.items()), actual["net"])
            self.assertEqual(sum(n for x, n in counts.items() if int(x) > 0), actual["improved"])
            self.assertEqual(sum(n for x, n in counts.items() if int(x) < 0), actual["lost"])


if __name__ == "__main__":
    unittest.main()
