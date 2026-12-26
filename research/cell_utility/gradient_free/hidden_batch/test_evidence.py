import json
import unittest

import hybrid as h
from .. import clinc as c
from ..hidden_federated import wire as w
from . import harness, study


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((study.HERE/"results.json").read_bytes())
        cls.prior = json.loads((study.previous.HERE/"results.json").read_bytes())

    def test_hashes_and_states(self):
        for key in study.FILES:
            self.assertEqual(c.digest((study.HERE/key).read_bytes()), self.data["sources"][key])
        self.assertTrue(self.data["small"]["passed"])
        self.assertEqual(self.data["small"]["maximum"], 15)
        self.assertTrue(all(self.data["setup"]["rejects"].values()))

    def test_all_possible_requests_and_intervals(self):
        self.assertEqual(set(self.data["support"]), set(map(str, h.SEEDS)))
        for seed, v in self.data["support"].items():
            for key in ("joined", "reduced"):
                accepted = self.prior[key]["records"][seed]["coverage"]["included"]
                self.assertEqual(sum(v[key]["histogram"]), accepted)
                self.assertEqual(v[key]["rows"], accepted)
            all_counts = v["all_batches"]
            n = sum(all_counts)
            self.assertEqual(n, v["stages"][-1])
            self.assertEqual(n*(n+1)//2, v["pairs"])
            self.assertEqual(v["removed"][0], 0)
            self.assertEqual(sum((j+8)*count for j, count in enumerate(all_counts)), v["removed"][-1])
            self.assertGreaterEqual(v["removed"][1], 8)
            self.assertLessEqual(v["removed"][1], 15)
            self.assertGreaterEqual(min(v["interval_min"], v["support_min"], v["joint"]["minimum"]), 8)
            self.assertEqual(v["joint"]["singleton"], 0)
            for index, dropped in enumerate(v["removed"]):
                observed = self.data["stages"][index]["records"][seed]["rows"]
                self.assertEqual(v["joined"]["rows"]-dropped, observed)

    def test_serial_checks_and_old_scores(self):
        for j, stage in enumerate(self.data["stages"]):
            summary = stage["summary"]
            # Reproduce the reduction in run order rather than JSON's lexical key order.
            original = {str(seed): stage["records"][str(seed)] for seed in h.SEEDS}
            self.assertEqual(study.summarize(original, stage["panels"]), summary)
            self.assertTrue(summary["verified"])
            self.assertEqual(summary["traffic"], harness.expected(3 if j == 4 else 4))
            for item in stage["records"].values():
                self.assertEqual(item["model_bytes"], 8*w.WEIGHTS)
                self.assertEqual(item["passed"], item["parameter"] < 1e-7 and item["gap"] < 1e-9
                                 and item["same_choice"])
                self.assertEqual(len(item["diagnostic"]["min_per_round"]), 48)
                if j:
                    self.assertEqual(len(item["diagnostic"]["changed_survivors"]), 48)
            for tag, panel in stage["panels"].items():
                prior = self.prior["reduced" if j == 4 else "joined"]["panels"][tag]["scores"]
                self.assertEqual(panel["one"], prior["remove_one"]["macro"])
                if j in (0, 4):
                    self.assertEqual(panel["macro"], prior["guarded"]["macro"])
                self.assertEqual(panel["delta_one"], panel["macro"]-panel["one"])
