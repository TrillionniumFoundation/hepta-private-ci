import json
from pathlib import Path
import unittest

from .audit import NAMES, PAIRS, saved, summary, targets


class Billing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = saved()
        cls.audit = json.loads(Path(__file__).with_name("audit.json").read_text())

    def test_actuals(self):
        for k, value in summary(self.data).items():
            self.assertEqual(value, self.audit[k])
        self.assertEqual(self.audit["check"], dict(groups=48, comparisons=36, alternatives=32))
        for domain in self.data["domains"].values():
            self.assertEqual(domain["masks"], targets(domain["training"]))
            self.assertEqual(domain["ipc"]["bills"]["received"], 13)
        self.assertEqual(self.audit["methods"]["O"]["extra_B"], 204)
        self.assertEqual(self.audit["methods"]["O"]["fit_B"], 139310)
        self.assertIsNone(self.audit["methods"]["R"]["required"])

    def test_partitions(self):
        groups = self.data["groups"]
        all_trials = groups["all"]
        self.assertEqual(all_trials["summary"]["trials"], 495)
        self.assertEqual(all_trials["summary"]["steps"], 5800)
        for subset in (("gpt", "claude", "o4"), ("airline", "retail"), ("trial2", "trial3", "trial4")):
            for arm in NAMES:
                for field, total in all_trials["lanes"][arm].items():
                    self.assertEqual(sum(groups[k]["lanes"][arm][field] for k in subset), total)
        for item in groups.values():
            for arm in NAMES:
                bill = item["lanes"][arm]
                self.assertEqual(bill["bits"]+bill["padding"], 8*bill["octets"])
            for row in item["comparisons"]:
                self.assertEqual(sum(row), item["summary"]["trials"])

    def test_selected_baselines(self):
        g = self.data["groups"]["all"]
        rows = g["lanes"]
        for k in ("B", "I", "D"):
            self.assertEqual(rows[k], rows["R"])
        self.assertEqual(rows["O"]["octets"]-rows["R"]["octets"], 1)
        self.assertEqual(rows["O"]["error"]-rows["R"]["error"], 181)
        self.assertEqual(g["comparisons"][PAIRS.index(("O", "R"))], [48, 47, 400])
        self.assertEqual(sum(row["O"][-1] for row in self.audit["hindsight"].values()), 1270)
        self.assertEqual(rows["P"]["octets"], rows["R"]["octets"])
