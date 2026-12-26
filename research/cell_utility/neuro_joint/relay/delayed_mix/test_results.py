import json
from unittest import TestCase

from ..task_mix.scoring import ORDERS,TOL
from .lock import HERE
from .replay import METHODS,MODES,counterexample,due
from .scoring import gates


class Report(TestCase):
    def test_replay(self):
        report = json.loads((HERE/"results.json").read_text())
        frozen = json.loads((HERE/"frozen.json").read_text())
        self.assertEqual(frozen["stamp"],report["stamp"])
        self.assertEqual(report["gates"],gates(report["panels"]))
        self.assertEqual(report["missing_counterexample"],counterexample())
        self.assertLess(report["drift"],TOL)
        for panel in report["panels"].values():
            for order in ORDERS:
                for mode in MODES:
                    r = panel[order][mode]
                    self.assertAlmostEqual(r["settled"]+r["balance"]+r["open"],.02)
                    self.assertGreaterEqual(r["balance"],0.)
                    self.assertGreaterEqual(r["open"],0.)
                    audit = r["tasks"]
                    n = audit["tasks"]
                    receipts = [k for _,k in sorted((due(i,mode),i) for i in range(n)
                                                     if due(i,mode) is not None)]
                    self.assertEqual(audit["received"],len(receipts))
                    self.assertEqual(audit["missing"],n-len(receipts))
                    self.assertEqual(audit["checks"],2*(1+2*n+len(receipts)))
                    self.assertEqual(audit["inversions"],
                                     sum(x>y for i,x in enumerate(receipts) for y in receipts[i+1:]))
                    if not audit["missing"]:
                        self.assertEqual(r["open"],0.)
                        self.assertAlmostEqual(r["settled"],r["scores"]["guard"]["final"])
                    metrics = r["scores"]
                    self.assertEqual(metrics["zero"],metrics["reference"])
                    self.assertFalse(metrics["guard"]["seeds_over"])
                    self.assertLessEqual(metrics["guard"]["max_prefix"],.02)
                    for method in METHODS:
                        m = metrics[method]
                        self.assertAlmostEqual((m["brier"]-metrics["reference"]["brier"])*n,m["final"])
                        self.assertLessEqual(m["final"],m["max_prefix"]+TOL)
