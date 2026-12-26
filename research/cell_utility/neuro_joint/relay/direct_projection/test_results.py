from hashlib import sha256
import json
from unittest import TestCase

from .lock import HERE
from .rectangles import METHODS,REPEATS


def read(name):
    return json.loads((HERE/name).read_text())


class Results(TestCase):
    def test_binding(self):
        source = read("source.json")
        self.assertEqual(source,read("results.json")["source"])
        for name,h in source["code"].items():
            self.assertEqual(h,sha256((HERE/name).read_bytes()).hexdigest())

    def test_cost(self):
        data = read("results.json")
        prior = read("../direct_schur/results.json")["panels"]
        self.assertEqual(data["repeats"],REPEATS)
        self.assertEqual(set(data["panels"]),set(prior))
        self.assertEqual(len(prior),12)
        for name,cases in data["panels"].items():
            self.assertEqual(len(cases),4)
            for j,step in enumerate(cases):
                self.assertEqual(step["bills"],[r["ledger"][j][2] for r in prior[name]["natural"]])
                self.assertEqual(len(step["digests"]),REPEATS+1)
                self.assertTrue(all(len(bytes.fromhex(h))==32 for h in step["digests"]))
                c = step["cost"]
                self.assertEqual(set(c),set(METHODS))
                self.assertEqual(c["inline"],c["c"])
                for k in METHODS:
                    self.assertGreater(c[k]["layout"],0)
                    n = 64 if k in ("inline","c") else 0
                    for key in ("forward","backward"):
                        self.assertEqual(c[k].get(key,0),n)
                        self.assertFalse(c[k].get(key+"_fallback",0))

    def test_clock(self):
        results = read("results.json")["panels"]
        for name in ("timing.json","timing_repeat.json"):
            clock = read(name)
            self.assertEqual(set(clock["panels"]),set(results))
            for p in clock["panels"].values():
                self.assertEqual(len(p),4)
                for case in p:
                    self.assertEqual(set(case["runs"]),set(METHODS))
                    for key,trials in case["runs"].items():
                        self.assertEqual(len(trials),REPEATS+1)
                        for t in trials:
                            self.assertEqual(t["single"],t["prepare"]+t["single_reduce"])
                            self.assertEqual(t["reuse"],t["prepare"]+t["reduce"])
                            self.assertGreater(t["reuse"],t["single"])
                            self.assertGreater(t["guard"],0)
                            self.assertTrue(all(v>=0 for v in t.values()))
                            if key in ("c","inline"):
                                self.assertGreater(t["native"],0)
                                self.assertLess(t["native"],t["products"])
