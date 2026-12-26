import json
from unittest import TestCase

from ..fit import SEEDS
from ..reduction.edit.adapt import STAGES
from .native import HERE
from .scoring import gates,speed
from .update import ARMS


class NativeScores(TestCase):
    def test_data(self):
        trial = json.loads((HERE/"results.json").read_text())
        frozen = json.loads((HERE/"frozen.json").read_text())
        lock = json.loads((HERE/"source.json").read_text())
        self.assertEqual(lock,frozen["source"])
        self.assertEqual(frozen["stamp"],trial["stamp"])
        self.assertEqual(sum(frozen["rows"]),83762)
        self.assertEqual(sum(frozen["rows"][:4]),42085)
        self.assertEqual(frozen["rows"][3],10642)
        self.assertEqual(gates(trial["paired"],trial["checks"],frozen["checks"]),trial["gates"])
        for s,record in frozen["checks"].items():
            self.assertEqual(len(frozen["order"][s]),3)
            for row in frozen["order"][s]:
                self.assertEqual(sorted(row),sorted(ARMS))
            for stage in STAGES:
                cert = record["certificate"][stage]
                self.assertLessEqual(cert["difference"],cert["bound"]+1e-9)
                self.assertEqual(cert["bound"],(cert["residual"]+cert["reference"])/4)
        for stage in STAGES:
            r = trial["summary"][stage]
            for k,paired in trial["paired"][stage].items():
                self.assertAlmostEqual(r["mixed"]["brier"]-r[k]["brier"],paired["brier"][0])

    def test_billing(self):
        clock = json.loads((HERE/"timing.json").read_text())
        self.assertEqual(speed(clock["train"]),clock["speed"])
        for seed in SEEDS:
            for run in clock["train"][str(seed)]:
                self.assertEqual(sorted(run),sorted(ARMS))
                for k,v in run.items():
                    for field in ("cpu","wall"):
                        self.assertEqual(v["charged"][field]+v["withdraw"][field],v["combined"][field])
                        if k in ("native_bp","full","matched"):
                            self.assertEqual(v["rebuild"],v["withdraw"])
        for field in ("cpu","wall"):
            report = clock["speed"][field]
            for k,comparison in report["compare"].items():
                for stage,trial in comparison.items():
                    a,b = report["median"]["mixed"][stage],report["median"][k][stage]
                    self.assertEqual(trial["passed"],trial["wins"]>=7 and a<b)
