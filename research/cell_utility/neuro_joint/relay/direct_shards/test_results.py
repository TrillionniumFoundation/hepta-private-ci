import json
from unittest import TestCase

from .lock import HERE
from .scoring import gates
from .wire import BITS,ELEMENTS,N,WIDTH


class Totals(TestCase):
    def test_fit(self):
        models = json.loads((HERE/"frozen.json").read_text())
        self.assertEqual(len(models["panels"]),24)
        self.assertEqual(models["source"],json.loads((HERE/"source.json").read_text()))
        for row in models["panels"].values():
            self.assertEqual(len(row["owners"]),8)
            self.assertEqual(row["rows"],sum(row["owners"]))
            self.assertLessEqual(row["norm"],21.)
            self.assertLess(row["max_residual"],1e-8)
            self.assertEqual(row["bytes"]["dense"],7*(8*ELEMENTS+24))
            self.assertEqual(row["bytes"]["model"],7*(8*N+24))
            self.assertEqual(row["bytes"]["replicas"],7*(8*N+20))

    def test_frames(self):
        report = json.loads((HERE/"results.json").read_text())
        models = json.loads((HERE/"frozen.json").read_text())
        self.assertEqual(models["stamp"],report["stamp"])
        self.assertEqual(report["gates"],gates(report["panels"]))
        self.assertEqual(set(report["panels"]),set(models["panels"]))
        for row in report["panels"].values():
            n,t = row["rows"],row["tasks"]
            for b in BITS:
                f = row["quantized"][str(b)]
                self.assertEqual(f["max_integer_error"],0)
                self.assertEqual(f["rows"],n)
                self.assertEqual(f["tasks"],t)
                self.assertEqual(f["setup"]["central"],4*N+40)
                self.assertEqual(f["setup"]["distributed"],4*N+8*40)
                self.assertEqual(f["distributed"]["partial"],7*(WIDTH[b]*n+20*t))
                self.assertEqual(f["distributed"]["ingress"]-f["central"]["ingress"],7*20*t)
                self.assertEqual(f["central"]["partial"],0)
                for link in ("central","distributed"):
                    costs = f[link]
                    self.assertEqual(costs["answer"],8*n+20*t)
                    self.assertEqual(costs["total"],sum(costs[k] for k in ("ingress","partial","answer")))
                    self.assertLessEqual(f["peak_task"][link],costs["total"])
