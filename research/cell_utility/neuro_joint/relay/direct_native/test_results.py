from hashlib import sha256
import json
from unittest import TestCase

from ..direct_line.solver import PRIMARY
from .bench import METHODS,REPEATS
from .report import HERE,counts,report


def load(name):
    return json.loads((HERE/name).read_text())


class Evidence(TestCase):
    def test_identity(self):
        bound = load("source.json")
        self.assertEqual(load("results.json")["source"],bound)
        self.assertEqual(bound["old"],load("../direct_line/frozen.json")["stamp"])
        for filename,h in bound["code"].items():
            self.assertEqual(sha256((HERE/filename).read_bytes()).hexdigest(),h)
        tests = bound["installed"]["checks"]
        self.assertEqual((tests["valid"],tests["rejected"],len(tests["interpreter"])),(37,14,15))
        self.assertTrue(tests["fallback"])

    def test_panels(self):
        actual = load("results.json")
        prior = load("../direct_line/frozen.json")["panels"]
        self.assertEqual(set(actual["panels"]),set(prior))
        self.assertEqual(len(prior),24)
        self.assertEqual(actual["repeats"],REPEATS)
        for key,row in actual["panels"].items():
            expected = prior[key]["variants"][PRIMARY]
            self.assertEqual(row["gap"],expected["gap"])
            self.assertEqual(row["steps"],len(expected["steps"]))
            self.assertEqual(row["accepted"],sum(int(s[1]) for s in expected["steps"]))
            self.assertEqual(row["spent"],expected["spent"])
            self.assertEqual(row["cap"],prior[key]["cap"])
            self.assertLessEqual(row["spent"],row["cap"])
            self.assertEqual(set(row["methods"]),set(METHODS))
            self.assertEqual(row["methods"]["integer"],dict(cost={}))
            native = row["methods"]["hia"]
            self.assertEqual(native,row["methods"]["c"])
            for n,j,m in (("forward","residuals",24),("backward","gradients",8)):
                self.assertEqual(native[j],m*row["steps"])
                self.assertEqual(native["cost"].get(n,0)+native["cost"].get(n+"_fallback",0),native[j])
        total = counts(actual)
        self.assertEqual([total[k] for k in ("steps","accepted","spent","cap")],[67,67,577255,632476])

    def test_clocks(self):
        for path in ("timing.json","timing_repeat.json"):
            log = load(path)
            self.assertEqual(set(log["panels"]),set(load("results.json")["panels"]))
            self.assertEqual(len(log["setup"]["builds"]),2)
            self.assertGreater(log["total"],log["binding"]+log["projection"])
            for arm in log["panels"].values():
                self.assertEqual(set(arm),set(METHODS))
                for method,v in arm.items():
                    self.assertEqual(len(v["pairs"]),REPEATS)
                    for pair in v["pairs"]:
                        cold = pair["cold"]
                        self.assertEqual(cold["standalone"],cold["preparation"]+cold["training"])
                        for row in pair.values():
                            self.assertEqual(row["training"],row["initial"]+row["engine"])
                            self.assertGreaterEqual(row["with_audit"],row["training"]+row["independent"])
                            if method!="integer":
                                self.assertGreaterEqual(row["engine"],sum(row["stages"].get(t,0)
                                                        for t in ("range","pack","native","unpack")))
            summary = report(log)
            for phase in ("cold","reused"):
                self.assertEqual(len(summary[phase]["ratios"]),3)
