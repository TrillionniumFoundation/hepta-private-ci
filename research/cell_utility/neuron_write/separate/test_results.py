"""Recompute scalar certificates, coverage and cost accounting without loading a model."""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
from unittest import TestCase

HERE = Path(__file__).parent


def read(file):
    return json.loads((HERE/file).read_bytes())


class Terminal(TestCase):
    def setUp(self):
        self.lock = read("sealed.json")
        self.r = read("results.json")
        self.raw = self.r["raw"]

    def test_identity(self):
        for k,h in self.lock["sources"].items():
            self.assertEqual(sha256((HERE/k).read_bytes()).hexdigest(),h)
        self.assertEqual(sha256((HERE/"sealed.json").read_bytes()).hexdigest(),self.r["lock"])
        self.assertEqual(self.lock["backward"],0)
        self.assertEqual(self.r["adoptions"],0)
        self.assertTrue(self.r["restored"])

    def test_lower_bound(self):
        for name,n in (("row",4),("few",5),("dual",6)):
            entry = self.lock["rows"][name]
            self.assertEqual(entry["weights"],self.lock["words"][name])
            self.assertEqual(len(entry["words"]),6)
            self.assertEqual(sum(x["qualified"] for x in entry["words"]),n)
            for q in entry["words"]:
                h,g,l = map(F,(q["anchor"],q["gap_norm"],q["min_length"]))
                self.assertEqual(q["radius"],4)
                self.assertEqual(h-96*g/l,F(q["bound"]))
                self.assertEqual(l>4 and h-96*g/l>=F(1,2),q["qualified"])
                if q["qualified"]:
                    self.assertFalse(l>8 and h-192*g/l>=F(1,2))
            if name!="row":
                for lo,hi in zip(entry["lower"],entry["upper"],strict=True):
                    self.assertLessEqual(lo,hi)
        self.assertTrue(self.r["proof"])

    def test_intervention(self):
        c = self.r["checks"]
        m = self.raw["dual"]
        self.assertEqual(sum(a["count"] for a in m.values()),1464)
        self.assertEqual(sum(a["outside"] for a in c.values()),7)
        self.assertEqual(c["wiki"]["outside"],7)
        self.assertEqual(sum(a["bounded_open"] for a in c.values()),540)
        self.assertLess(max(a["drift"] for a in c.values()),.00001)
        for k,x in c.items():
            self.assertEqual(x["bounded_open"],m[k]["active"])
            self.assertEqual(x["positive_miss"],0)
            if x["bounded_open"]:
                self.assertGreater(x["minimum_margin"],5)
        for k,n in (("paraphrase",264),("transfer",144)):
            self.assertEqual(n,c[k]["positive_inside"])
            self.assertEqual(m[k]["hits"],m[k]["correct_gate"])
            self.assertEqual(n,m[k]["hits"])
            self.assertEqual(n,self.raw["adam"][k]["hits"])
            self.assertEqual(sum(m[k]["by_task"]),n)
        self.assertTrue(self.r["conditional"] and self.r["coverage"])

    def test_locality(self):
        for name in ("dual","eight","adam","semantic"):
            r = self.raw[name]
            for k in ("conflict","wiki"):
                self.assertEqual(r[k]["kept"],r[k]["count"])
                self.assertEqual(r[k]["kl"],0)
            self.assertEqual((r["near"]["active"],r["near"]["kept"]),(132,156))
        self.assertGreater(self.raw["dual"]["near"]["kl"],self.raw["semantic"]["near"]["kl"])
        self.assertEqual(self.raw["dual"]["paraphrase"]["hits"]-self.raw["semantic"]["paraphrase"]["hits"],43)
        self.assertFalse(self.r["complete"])

    def test_controls_and_cost(self):
        sizes = self.lock["sizes"]
        for k in ("adam","semantic"):
            for a,b in zip(sizes[k],sizes[k+"_norm"],strict=True):
                self.assertAlmostEqual(a,b,places=5)
        for run in (read("times.json"),read("timing.json")["train"]):
            self.assertEqual(len(run["rounds"]),4)
            for k in ("cpu_ms","wall_ms"):
                for a in run["rounds"]:
                    self.assertAlmostEqual(a["primary"][k],sum(a[t][k] for t in ("direction","prepare","certify")))
                self.assertEqual(median(a["primary"][k] for a in run["rounds"][1:]),run["median"]["primary"][k])
