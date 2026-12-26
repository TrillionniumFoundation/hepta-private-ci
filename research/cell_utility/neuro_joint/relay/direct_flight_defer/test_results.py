import unittest
from ..direct_flight.simulator import digest
from .report import read
from .run import lock
from .rollout import MODES, DETAIL
from .experiment import summarize


class PublishedDefer(unittest.TestCase):
    def test_selected(self):
        selected = read("selection")
        prior = read("../direct_flight_factor/selection")
        self.assertEqual(selected["source"], lock())
        for name in ("original", "exchanged"):
            obs = selected[name]["observed"]
            self.assertEqual(len(obs["panels"]), 17)
            for j, order in enumerate(obs["panels"]):
                self.assertEqual(len(order), 4)
                for i, panel in enumerate(order):
                    previous = prior[name]["observed"]["panels"][j][i]["11"]
                    self.assertEqual(previous, panel["always"])
                    self.assertEqual(set(panel), set(MODES))
                    details = obs["details"][j][i]
                    base = dict(zip(DETAIL, details["always"]["stats"], strict=True))
                    for k in MODES:
                        d = details[k]
                        v = dict(zip(DETAIL, d["stats"], strict=True))
                        self.assertEqual(v["late"], v["repair"]+v["covered"]+v["forgotten"])
                        self.assertEqual(v["markers"], v["late"]+v["equal"])
                        self.assertEqual(v["checks"], panel[k][1])
                        self.assertEqual(panel[k][5], 3080+70*144+v["up"]+v["down"])
                        if k in ("equal", "defer"):
                            self.assertEqual(d["changed_arms"]+d["day_mismatch"], 0)
                            self.assertEqual(panel[k][:5]+panel[k][6:-1], previous[:5]+previous[6:-1])
                            self.assertLessEqual(v["up"]-base["up"], 2*v["queued"])
                            self.assertLessEqual(v["down"]-base["down"], 14*v["late"])
                            self.assertEqual(v["changes"], base["changes"])

    def test_paired(self):
        selected, results = read("selection"), read("results")
        self.assertEqual(results["source"], lock())
        self.assertEqual(results["selection"], digest(selected))
        self.assertEqual(results["exact"], digest(read("../direct_flight_exact/results")))
        old = read("../direct_flight_factor/results")
        for name in ("original", "exchanged"):
            obs, report = selected[name]["observed"], results[name]["report"]
            self.assertEqual(report, summarize(obs["panels"], report["rows"], obs["details"]))
            for j, group in enumerate(report["rows"]):
                for i, rows in enumerate(group):
                    prior = old[name]["report"]["rows"][j][i]["11"]
                    self.assertEqual(rows["always"][:3], prior[:3])
                    self.assertEqual(rows["always"][-2:], prior[-2:])
                    for key, row in rows.items():
                        x = obs["panels"][j][i][key]
                        self.assertEqual(row[0], row[2]+x[2]+x[3])
                        self.assertEqual(row[1], sum(row[-1])-4863080)
                        self.assertEqual(row[1], row[0]*10000-(4860+x[0]+x[1])*1000-x[5])
                        self.assertLessEqual(row[0], x[8])
