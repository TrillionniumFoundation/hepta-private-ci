import unittest
from ..direct_flight.simulator import digest
from .report import read
from .run import lock
from .rollout import RULES, COLUMNS
from .experiment import anchor, summarize


class PublishedShared(unittest.TestCase):
    def test_selected(self):
        selected = read("selection")
        prior = read("../direct_flight_retry_order/selection")
        self.assertEqual(selected["source"], lock())
        for name in ("original", "exchanged"):
            obs = selected[name]["observed"]
            self.assertEqual(len(obs["panels"]), 17)
            for j, order in enumerate(obs["panels"]):
                self.assertEqual(len(order), 4)
                for i, panel in enumerate(order):
                    anchor(panel, prior[name]["observed"]["panels"][j][i])
                    self.assertEqual(set(panel), set(RULES))
                    for rule, vals in panel.items():
                        x = dict(zip(COLUMNS, vals, strict=True))
                        calls = x["empty"]+x["price"]
                        self.assertLessEqual(calls, 96+x["both"])
                        self.assertLessEqual(x["empty_gain"], x["empty"])
                        self.assertLessEqual(x["price_gain"], x["price"])
                        self.assertLessEqual(x["rounds"], calls)
                        self.assertLessEqual(calls, 8*x["rounds"])
                        if not rule.startswith("double"):
                            self.assertEqual(x["both"], 0)
                            self.assertLessEqual(x["peak"], 1)
                    self.assertEqual(panel["empty"][0], panel["double"][0])
                    self.assertEqual(panel["empty"][5], panel["double"][5])
                    self.assertEqual(panel["price"][5], panel["none"][5])

    def test_scores(self):
        selected, scored = read("selection"), read("results")
        self.assertEqual(scored["selection"], digest(selected))
        self.assertEqual(scored["source"], lock())
        old = read("../direct_flight_retry_order/results")
        for name in ("original", "exchanged"):
            obs = selected[name]["observed"]
            report = scored[name]["report"]
            self.assertEqual(report, summarize(obs["panels"], report["rows"]))
            for j, order in enumerate(report["rows"]):
                for i, rows in enumerate(order):
                    for prev, key in (("none", "none"), ("conditional", "empty")):
                        original = old[name]["report"]["rows"][j][i][prev]
                        self.assertEqual(original[:2], rows[key][:2])
                        self.assertEqual(original[4:], rows[key][3:])
                    self.assertEqual(rows["none"][2], rows["price"][2])
                    self.assertEqual(rows["empty"][2], rows["double"][2])
                    for key, row in rows.items():
                        x = obs["panels"][j][i][key]
                        self.assertEqual(row[0], row[2]+x[2]+x[3])
                        self.assertEqual(row[1], sum(row[-1])-4863080)
                        self.assertEqual(row[1], row[0]*10000-(4860+x[0]+x[1])*1000-x[5])
                        self.assertLessEqual(row[0], x[8])
