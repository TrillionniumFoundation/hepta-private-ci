from hashlib import sha256
import json
from pathlib import Path
from unittest import TestCase

HERE = Path(__file__).parent


class Outcomes(TestCase):
    def setUp(self):
        self.report = json.loads((HERE/"results.json").read_bytes())

    def test_draw_and_replay(self):
        r = self.report
        older = json.loads((HERE/"exposed.json").read_bytes())
        self.assertEqual(older["counts"]["exhaustive"],1)
        self.assertEqual(r["source"],older["source"])
        for k,v in r["source"].items():
            self.assertEqual(sha256((HERE/k).read_bytes()).hexdigest(),v)
        self.assertEqual(r["overlap"],dict(common=0,last_6048=0,previous=656,unique=4096))
        self.assertEqual(r["seed"],(HERE/"seed.txt").read_text().strip())
        self.assertEqual(older["trace"],json.loads((HERE/"../coalition/results.json").read_bytes())["trace"])
        self.assertEqual(r["counts"]["probes"],144)
        self.assertEqual(r["adoptions"]+r["payments"],0)
        self.assertNotEqual(older["trace"],r["trace"])

    def test_simultaneous(self):
        self.assertEqual(self.report["tests"],dict(replace=True,single=False))
        for v in self.report["law"].values():
            c = v["comparisons"]
            self.assertGreater(c["replace"]["paired"][0],0)
            self.assertLess(c["single"]["paired"][1],0)
            self.assertTrue(all(c["replace"]["checks"].values()))
            self.assertFalse(any(c["single"]["checks"].values()))
            for k in ("J","calls","mean","pooled_CVaR95"):
                x,y,z = [v["paths"][m][-1]["values"][k] for m in ("replace","joint","single")]
                if k in ("calls","pooled_CVaR95"):
                    x,z = z,x
                self.assertLess(x[1],y[0])
                self.assertLess(y[1],z[0])

    def test_transition_accounting(self):
        for label,v in self.report["law"].items():
            d = v["paths"]
            for curve in d.values():
                self.assertEqual(len(curve),9)
                self.assertEqual(curve[:2],d["first"][:2])
                for prev,row in zip(curve,curve[1:]):
                    p = row["probability"]
                    self.assertLessEqual(p["J_up"]+p["J_down"],p["changed"]+1.e-16)
                    self.assertLessEqual(row["different_orders"],row["multiple"]/4096)
                    for k,delta in row["shift"].items():
                        self.assertAlmostEqual(delta[0],row["values"][k][0]-prev["values"][k][0],places=13)
            self.assertEqual(d["replace"][-1]["multiple"],0)
            self.assertEqual(d["single"][-1]["multiple"],2)
            self.assertEqual(d["joint"][-1]["multiple"],146)
            for name in ("joint","single"):
                down = sum(t["probability"]["J_down"] for t in d[name])
                if label=="learned":
                    self.assertEqual(down,0)
                    self.assertTrue(all(t["shift"]["J"][0]>=-1.e-18 for t in d[name][1:]))
                else:
                    self.assertGreater(down,0)
