from hashlib import sha256
import json
from unittest import TestCase

from .metric import METHODS,PRIMARY
from .report import HERE,summarize
from .scoring import ARMS,DOMAINS,TEACHERS,reports


def load(name):
    return json.loads((HERE/name).read_text())


class PriorEvidence(TestCase):
    def test_frozen(self):
        frozen = load("frozen.json")
        prior = load("../direct_roots/frozen.json")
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
        self.assertEqual(len(frozen["diagnostics"]),192*len(METHODS))
        for values in frozen["diagnostics"].values():
            row = dict(zip(frozen["audit_fields"],values,strict=True))
            self.assertGreater(row["off_truth"],0)
            self.assertGreater(row["lambda_low"],0)
            self.assertEqual(row["condition"],row["lambda_high"]/row["lambda_low"])
            self.assertGreaterEqual(row["condition"],1.)
            self.assertLessEqual(row["renormalized"],7)

    def test_scores(self):
        frozen = load("frozen.json")
        results = load("results.json")
        prior = load("../direct_roots/results.json")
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
        summary = summarize(frozen,results,load("timing.json"))
        self.assertEqual(len(summary["mixed"]),6)
        for row in summary["methods"].values():
            self.assertGreater(row["ms"]["standalone"],row["ms"]["search"])
            self.assertEqual(row["all"]["feasible"],192)
            self.assertEqual(row["mix"]["feasible"],48)
