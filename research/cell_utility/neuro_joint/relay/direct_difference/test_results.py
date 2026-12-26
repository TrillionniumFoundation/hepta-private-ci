from hashlib import sha256
import json
from unittest import TestCase

from .difference import METHODS,PRIMARY
from .report import HERE,summarize
from .scoring import ARMS,DOMAINS,TEACHERS,reports


def load(name):
    return json.loads((HERE/name).read_text())


class DifferenceEvidence(TestCase):
    def test_frozen(self):
        frozen = load("frozen.json")
        prior = load("../direct_secant/frozen.json")
        self.assertEqual(frozen["source"],load("source.json"))
        for n,h in frozen["source"]["code"].items():
            self.assertEqual(sha256((HERE/n).read_bytes()).hexdigest(),h)
        self.assertEqual(frozen["source"]["prior"],prior["stamp"])
        self.assertEqual(frozen["fields"],prior["fields"])
        self.assertEqual(set(frozen["panels"]),set(prior["panels"]))
        total = steps = 0
        for key,arm in frozen["panels"].items():
            self.assertEqual(len(arm["roots"]),8)
            for i,row in enumerate(arm["roots"]):
                old = prior["panels"][key]["roots"][i]
                for k in ("costs","plan","spent","old"):
                    self.assertEqual(row[k],old[k])
                total += row["spent"]
                steps += row["plan"]["rounds"]
                self.assertEqual(set(row["variants"]),set(METHODS))
                for name in METHODS[:1]:
                    self.assertEqual(row["variants"][name],old["variants"][name])
                for metrics in row["variants"].values():
                    v = dict(zip(frozen["fields"],metrics,strict=True))
                    self.assertGreaterEqual(v["minimum"],4.-1e-8)
                    self.assertLessEqual(v["gap"],v["objective"]+1e-9)
                    self.assertLessEqual(v["distance"],v["coefficients"]+1e-9)
                    self.assertLessEqual(v["accepted"],row["plan"]["rounds"])
        self.assertEqual((steps,total),(540,4641420))
        for name in METHODS[1:]:
            data = frozen["diagnostics"][name]
            self.assertEqual(data["terms"],7*(steps-192))
            self.assertLessEqual(data["clipped"]+data["rejected"],data["terms"])
            self.assertGreaterEqual(data["metrics"]["actual"]["minimum"],0)
            self.assertGreaterEqual(data["metrics"]["radius"]["minimum"],0)
            self.assertGreaterEqual(data["metrics"]["error_l2"]["minimum"],0)
    def test_scores(self):
        frozen = load("frozen.json")
        results = load("results.json")
        prior = load("../direct_secant/results.json")
        self.assertEqual(results["stamp"],frozen["stamp"])
        self.assertEqual(results["primary"],PRIMARY)
        # The scorer resolves ties in experiment order. Sorted JSON keys change that order.
        order = [f"{d}_{t}_{a}" for d in DOMAINS for t in TEACHERS for a in ARMS]
        self.assertEqual(set(order),set(results["panels"]))
        restored = {k:results["panels"][k] for k in order}
        for k,v in reports(restored,frozen["panels"]).items():
            self.assertEqual(v,results[k])
        for k,v in results["panels"].items():
            old = prior["panels"][k]
            self.assertEqual(v["center"],old["center"])
            for i,r in enumerate(v["roots"]):
                for name in ("anchor",*METHODS[:1]):
                    self.assertEqual(r[name],old["roots"][i][name])
                if frozen["panels"][k]["roots"][i]["plan"]["rounds"]==1:
                    for name in METHODS:
                        self.assertEqual(r[name],old["roots"][i]["secant"])
        for table in results["groups"].values():
            self.assertEqual(table["one"]["feasible"],96)
            self.assertEqual(table["multiple"]["feasible"],96)
            self.assertEqual(table["one"]["wins"],0)
            self.assertEqual(table["one"]["improved"],0)
        summary = summarize(frozen,results,load("timing.json"))
        self.assertEqual(len(summary["mixed"]),6)
        for row in summary["methods"].values():
            self.assertGreater(row["ms"]["standalone"],row["ms"]["search"])
            self.assertEqual(row["all"]["feasible"],192)
            self.assertEqual(row["mix"]["feasible"],48)
