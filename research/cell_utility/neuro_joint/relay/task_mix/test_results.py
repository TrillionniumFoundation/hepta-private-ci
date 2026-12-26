import json
from math import log
from unittest import TestCase

from .lock import HERE
from .mix import K,NAMES,RATES,TOL,counterexample
from .scoring import ORDERS,gates


class Summary(TestCase):
    def test_record(self):
        frozen = json.loads((HERE/"frozen.json").read_text())
        report = json.loads((HERE/"results.json").read_text())
        self.assertEqual(report["stamp"],frozen["stamp"])
        self.assertEqual(report["counterexample"],counterexample())
        self.assertEqual(report["gates"],gates(report["panels"]))
        self.assertEqual(len(report["panels"]),6)
        for name,panel in report["panels"].items():
            self.assertLess(panel["drift"],TOL)
            cost = panel["costs"]
            self.assertEqual(cost["label_bits"],cost["rows"])
            self.assertEqual(cost["response_bytes"],cost["rows"]*8)
            self.assertEqual(cost["projection_bytes"],cost["rows"]*35)
            fit = frozen["panels"][name]
            self.assertEqual(2*fit["half_rows"],fit["rows"])
            self.assertEqual(fit["bytes"],K*241*8)
            for order in ORDERS:
                r = panel[order]
                n = r["tasks"]
                self.assertLessEqual(cost["label_bits"],cost["label_bytes_by_task"]*8)
                self.assertLessEqual(cost["label_bytes_by_task"]*8-cost["label_bits"],n*7)
                m = r["metrics"]
                for key,v in m.items():
                    a = n//2
                    self.assertAlmostEqual(v["brier"],(v["first_half"]*a+v["last_half"]*(n-a))/n)
                    if key not in RATES:
                        self.assertAlmostEqual(v["brier"],panel["forward"]["metrics"][key]["brier"])
                for key,rate in RATES.items():
                    b = r["bounds"][key]
                    self.assertLess(max(b["max_residual"].values()),TOL)
                    for w in b["weights"].values():
                        self.assertAlmostEqual(sum(w),1.)
                    self.assertAlmostEqual(b["bound"],log(K)/(rate*n))
                    self.assertLess(b["worst_seed_vs_best"],b["bound"]+TOL)
                    for expert in NAMES:
                        diff = m[key]["brier"]-m[expert]["brier"]
                        self.assertAlmostEqual(diff,b["regret"][expert])
                        self.assertLess(diff,b["worst_seed_vs_best"]+TOL)
