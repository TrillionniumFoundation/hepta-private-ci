import json
from unittest import TestCase

from prefix import DOMAINS
from ..teacher_transfer.streams import ARMS,TEACHERS
from .lock import HERE
from .scoring import report
from .solver import FIELDS,METHODS,PRIMARY
from .wire import budget


def read(name):
    return json.loads((HERE/(name+".json")).read_text())


class Conditions(TestCase):
    def test_training(self):
        frozen = read("frozen")
        prior = read("../direct_roots/frozen")
        self.assertEqual(tuple(frozen["fields"]),FIELDS)
        self.assertEqual(frozen["source"],read("source"))
        self.assertEqual(len(frozen["panels"]),24)
        for key,panel in frozen["panels"].items():
            ref = prior["panels"][key]["roots"][0]
            self.assertEqual(panel["cap"],ref["plan"]["cap"])
            self.assertEqual(panel["old"],ref["old"])
            plan = budget(panel["cap"])
            count = plan["rounds"]
            self.assertEqual(set(panel["variants"]),set(METHODS))
            for name,v in panel["variants"].items():
                self.assertEqual(v["plan"],plan)
                if not count:
                    self.assertNotIn("steps",v)
                    continue
                self.assertEqual(sum(v["costs"].values()),plan["spent"])
                self.assertEqual(len(v["steps"]),count)
                self.assertEqual(plan["spent"],7735+7*(835*count+6*count*(count+1)+8))
                best = float("inf")
                previous = None
                for i,step in enumerate(v["steps"],1):
                    r = dict(zip(FIELDS,step,strict=True))
                    if previous is not None:
                        self.assertEqual(r["before"],previous)
                    self.assertLessEqual(r["actual_change"],r["upper_change"])
                    self.assertEqual(r["accepted"],r["upper_change"]<0)
                    self.assertLessEqual(r["after"],r["before"])
                    previous = r["after"]
                    self.assertLessEqual(r["gap"],r["certificate"]+1e-9)
                    self.assertLessEqual(r["distance"],r["radius"]+1e-9)
                    self.assertLessEqual(r["rank"],i+1)
                    self.assertLessEqual(r["oracle"],best+1e-8)
                    self.assertLessEqual(r["oracle"],r["continuous"]+1e-8)
                    best = r["oracle"]
            if count:
                for name,v in panel["scalar"].items():
                    self.assertEqual(v["spent"],7735+5845*v["rounds"])
                    self.assertEqual(v["rounds"],count if name.endswith("_count") else ref["plan"]["rounds"])

    def test_scoring(self):
        frozen,results = read("frozen"),read("results")
        self.assertEqual(results["stamp"],frozen["stamp"])
        self.assertEqual(results["primary"],PRIMARY)
        keys = [f"{d}_{t}_{a}" for d in DOMAINS for t in TEACHERS for a in ARMS]
        panels = {k:results["panels"][k] for k in keys}
        self.assertEqual(results["all_arms"],report(panels))
        self.assertEqual(results["mixtures"],report({k:v for k,v in panels.items() if k.endswith("_pair")}))

    def test_clocks(self):
        for item in read("timing")["fit"]["panels"].values():
            for name in METHODS:
                c = item[name]
                if c:
                    accounted = sum(c[k] for k in ("initial","factor","gradient","moments","solve",
                                                   "validation","certificate"))
                    self.assertGreaterEqual(c["total"],accounted)
