import unittest
from ..direct_flight.simulator import digest
from .report import read
from .run import lock
from .rollout import MODES
from .experiment import summarize


class PublishedFactor(unittest.TestCase):
    def test_selected(self):
        selected = read("selection")
        prior = read("../direct_flight_shared/selection")
        self.assertEqual(selected["source"], lock())
        for name in ("original", "exchanged"):
            obs = selected[name]["observed"]
            self.assertEqual(len(obs["panels"]), 17)
            for j, order in enumerate(obs["panels"]):
                self.assertEqual(len(order), 4)
                for i, panel in enumerate(order):
                    old = prior[name]["observed"]["panels"][j][i]
                    self.assertEqual(old["joint"], panel["00"])
                    self.assertEqual(old["joint_merge"], panel["11"])
                    self.assertEqual(set(panel), set(MODES))
                    cause = obs["first"][j][i]
                    if cause["first_decision"] is not None:
                        self.assertLessEqual(cause["first_mask"], cause["first_decision"])
                        self.assertTrue(cause["arm_change"] or cause["purchase_change"])
                        self.assertLessEqual(cause["pivotal"], cause["candidates"])
                        self.assertEqual(cause["origin"] == "unresolved", cause["pivotal"] != 1)
                    for v in panel.values():
                        self.assertLessEqual(v[0]+v[1], 96)
                        self.assertLessEqual(v[2], v[0])
                        self.assertLessEqual(v[3], v[1])

    def test_scores(self):
        selected, scored = read("selection"), read("results")
        self.assertEqual(scored["selection"], digest(selected))
        self.assertEqual(scored["source"], lock())
        prior = read("../direct_flight_shared/results")
        for name in ("original", "exchanged"):
            obs = selected[name]["observed"]
            report = scored[name]["report"]
            self.assertEqual(report, summarize(obs["panels"], report["rows"], obs["first"]))
            for j, order in enumerate(report["rows"]):
                for i, rows in enumerate(order):
                    old = prior[name]["report"]["rows"][j][i]
                    for key, k in (("joint", "00"), ("joint_merge", "11")):
                        self.assertEqual(rows[k][:3], old[key][:3])
                        self.assertEqual(rows[k][-2:], old[key][-2:])
                    self.assertEqual(rows["00"][3:6], [0, 0, 0])
                    for key, row in rows.items():
                        x = obs["panels"][j][i][key]
                        self.assertEqual(row[0], row[2]+x[2]+x[3])
                        self.assertEqual(row[1], sum(row[-1])-4863080)
                        self.assertEqual(row[1], row[0]*10000-(4860+x[0]+x[1])*1000-x[5])
                        self.assertLessEqual(row[0], x[8])
