import json
import unittest

import numpy as np

import hybrid as h
from .. import clinc as c
from ..hidden_federated import study as previous
from . import protocol as a, run_workers as run, study


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((study.HERE/"results.json").read_bytes())

    def test_provenance_population_and_setup(self):
        for key in study.FILES:
            self.assertEqual(c.digest((study.HERE/key).read_bytes()), self.data["sources"][key])
        sizes = self.data["setup"]["counts"]
        self.assertEqual(sum(sizes), 6076)
        self.assertEqual(self.data["joined"]["rows"], sum(sizes))
        self.assertEqual(self.data["reduced"]["rows"], sum(sizes[1:]))
        self.assertEqual(self.data["setup"]["install"], dict(down=6076*(8*97+1)+4*20, up=4*12, exchanges=1))
        self.assertNotIn("receipts", json.dumps(self.data))

    def test_bytes_and_population_support(self):
        for phase in ("joined", "reduced"):
            doc = self.data[phase]
            for seed, row in doc["records"].items():
                self.assertEqual(int(seed) in h.SEEDS, True)
                self.assertSetEqual(set(row), set(a.METHODS))
                for name, item in row.items():
                    metadata = item.get("centroids", {})
                    budget = run.budget(name, doc["active"], metadata.get("rounds", 0))
                    for field, expected in budget.items():
                        self.assertEqual(item[field], expected)
                    for tag, value in item["traffic"].items():
                        self.assertEqual(value, sum(item[k][tag] for k in budget))
                    if name not in a.BP:
                        self.assertEqual(metadata["atomic_centers"], 30 if name == "exact" else 0)
                        if name != "exact":
                            self.assertEqual(metadata["singleton_sums"], 0)
                        if a.rule(name) == "restricted":
                            self.assertEqual(metadata["rounds"], 8)
                            self.assertGreaterEqual(metadata["min_upload"], 8)
                            self.assertLessEqual(max(metadata["included_rows"]), doc["rows"])
                        if "verification" in item:
                            self.assertEqual(item["same_assignments"], True)

    def test_gates_and_previous_panels(self):
        historical = json.loads((previous.HISTORY/"results.json").read_bytes())["results"]
        for phase in ("joined", "reduced"):
            doc = self.data[phase]
            self.assertEqual(study.summarize(doc["records"], doc["panels"]), doc["summary"])
            for name in (*a.RULES, "sync_bp"):
                for row in doc["records"].values():
                    audit = row[name]["verification"]
                    self.assertEqual(audit["passed"], max(audit["hidden"], audit["readout"]) < 1e-7
                        and audit["gap"] < 1e-9 and audit["same_selection"]
                        and row[name].get("same_assignments", True))
            for tag, panel in doc["panels"].items():
                old = historical[tag]["filtered"]
                self.assertEqual(panel["rows"], old["rows"])
                for name, data in panel["scores"].items():
                    self.assertAlmostEqual(data["macro"], np.mean(data["by_seed"]))
                    self.assertEqual(data["delta_bp"], data["macro"]-panel["scores"]["sync_bp"]["macro"])
                    if phase == "joined" and name in ("sync_bp", "exact"):
                        reference = "bp" if name == "sync_bp" else "projection"
                        self.assertEqual(old["scores"][reference]["macro"], data["macro"])
        for values in self.data["reduced"]["changed_assignments"].values():
            self.assertEqual(values["static"], dict(affected=0, changed=0))

    def test_posthoc_counts_and_toy_support(self):
        from . import incidence, reference
        import hybrid as h
        counts = json.loads((study.HERE/"incidence.json").read_bytes())
        for f, digest in counts["sources"].items():
            self.assertEqual(c.digest((study.HERE/f).read_bytes()), digest)
        for phase in ("joined", "reduced"):
            for row in counts[phase].values():
                for mode in a.RULES:
                    stats = row[mode]
                    self.assertGreater(stats["singleton"], 0)
                    self.assertLessEqual(stats["singleton"], stats["rows_below_eight"])
        # Synthetic vectors only. A singleton code cell exposes the whole standardized vector.
        x = h.augment(np.arange(18).reshape(6, 3))
        y = np.eye(10)[[0, 0, 1, 0, 1, 1]]
        groups = np.array([0, 0, 0, 1, 0, 0], dtype=np.uint8)
        toy = incidence.count(y, np.zeros(len(x), dtype=int), groups)
        self.assertEqual(toy["singleton"], 1)
        gram = x.T @ x
        cross = x.T @ reference.public_code(y, groups, 11)
        total = gram[:, -1]
        domain = (cross[:, 0]+total)/2
        np.testing.assert_array_equal(cross[:, 11]+total-domain, x[3])

    def test_frozen_success_and_changed_outputs(self):
        for phase in ("joined", "reduced"):
            s = self.data[phase]["summary"]
            for name in (*a.RULES, "sync_bp"):
                self.assertTrue(s[name]["verified"])
            self.assertLess(s["sparse"]["bytes"], s["local_bp"]["bytes"])
            self.assertGreater(s["sparse"]["exchanges"], s["local_bp"]["exchanges"])
        for panel in self.data["reduced"]["panels"].values():
            self.assertGreater(panel["scores"]["static"]["withdraw_changes"], 0)
