import unittest

from ..direct_flight.simulator import digest
from .report import read
from .run import lock
from .experiment import FIELDS, POLICIES, ORDERS, SEEDS, summarize, anchor


class PublishedOrders(unittest.TestCase):
    def test_selected(self):
        selected, base = read("selection"), read("../direct_flight_retry/selection")
        self.assertEqual(selected["source"], lock())
        for name in ("original", "exchanged"):
            obs = selected[name]["observed"]
            self.assertEqual((obs["orders"], obs["seeds"]), (list(ORDERS), list(SEEDS)))
            self.assertEqual(len(obs["panels"]), 17)
            for j, order in enumerate(obs["panels"]):
                self.assertEqual(len(order), 4)
                for i, panel in enumerate(order):
                    if j == 0:
                        anchor(panel, base[name]["observed"], i)
                    self.assertEqual(set(panel), set(POLICIES))
                    for key, row in panel.items():
                        v = dict(zip(FIELDS, row, strict=True))
                        self.assertEqual(v["calls"], 4860+v["extra"])
                        self.assertGreaterEqual(v["wire"], 3080+70*144)
                        self.assertLessEqual(v["extra"], v["rounds"]*8)
                        self.assertLessEqual(v["rounds"], v["extra"])
                        self.assertLessEqual(v["rescued"], v["extra"])
                        self.assertLessEqual(v["rescued"], v["feasible"])
                        if key != "uncapped":
                            self.assertLessEqual(v["peak_cell_day"], 1)
                            self.assertLessEqual(v["extra"], 96)
                    if panel["uncapped"][-1] <= 1:
                        self.assertEqual(panel["conditional"], panel["uncapped"])

    def test_results(self):
        results, selected = read("results"), read("selection")
        exact = read("../direct_flight_exact/results")
        prior = read("../direct_flight_retry/results")
        self.assertEqual(results["selection"], digest(selected))
        self.assertEqual(results["exact"], digest(exact))
        self.assertEqual(results["source"], lock())
        for name in ("original", "exchanged"):
            report = results[name]["report"]
            observed = selected[name]["observed"]["panels"]
            self.assertEqual(report, summarize(observed, report["rows"]))
            for j, order in enumerate(report["rows"]):
                ceiling = exact[name]["comparison"]["profiles"][j]["upper"]
                for i, rows in enumerate(order):
                    if j == 0:
                        for k, k0 in (("none", "none"), ("uncapped", "conditional_merge")):
                            old = prior[name]["report"]["rows"]["4"][i][k0]
                            self.assertEqual(rows[k][:3], old[:3])
                            self.assertEqual(rows[k][3:7], [old[4]]+old[6:9])
                    for key, raw in rows.items():
                        panel = observed[j][i][key]
                        self.assertLessEqual(raw[0], panel[5])
                        self.assertEqual(raw[1], sum(raw[-1])-4863080)
                        self.assertEqual(raw[1], raw[0]*10000-1000*panel[0]-panel[1])
                        self.assertEqual(raw[2]+panel[6], raw[0]-rows["none"][0])
                        self.assertEqual(raw[7], raw[0]-ceiling)
