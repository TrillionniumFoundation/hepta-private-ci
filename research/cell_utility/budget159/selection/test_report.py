from pathlib import Path
from unittest import TestCase
import json

from .panel import source
from .controls import GROUPS,CONTROL
from ..dominance.bounds import gates

HERE = Path(__file__).parent


def read(name):
    return json.loads((HERE/name).read_bytes())


class Published(TestCase):
    def setUp(self):
        self.r = read("results.json")
        self.old = read("exposed.json")

    def test_sources(self):
        self.assertEqual(source(),self.r["source"])
        self.assertEqual(source(),self.old["source"])
        self.assertEqual(self.r["seed"],(HERE/"seed.txt").read_text().strip())
        self.assertEqual(self.r["overlap"],dict(previous=656,common=0,unique=4096,last_10144=0))
        self.assertEqual(self.r["payments"]+self.r["adoptions"],0)
        self.assertNotEqual(self.r["trace"],self.old["trace"])
        before = read("../admission/results.json")
        for k,v in before["law"].items():
            for a,b in (("mixture","single"),("pooled","replace")):
                self.assertEqual(self.old["law"][k]["values"][a],v["paths"][b][-1]["values"])

    def test_tallies(self):
        for k in GROUPS:
            self.assertEqual(len(read("models.json")[k]),8)
        for r in (self.old,self.r):
            self.assertEqual(r["counts"]["probes"],16*34)
            for k,x in r["tally"].items():
                self.assertEqual(x["changed"],x["greatest"]+x["incomparable"])
                self.assertLessEqual(x["incomparable"],x["multiple"])
                self.assertGreaterEqual(x["distinct"],x["changed"]+x["multiple"])
            self.assertGreaterEqual(r["tally"]["hybrid"]["changed"],r["tally"]["single"]["changed"])

    def test_primary(self):
        flags = []
        for v in self.r["law"].values():
            q = v["values"]
            for k in CONTROL:
                row = v["comparisons"][k]
                self.assertEqual(gates(q[k],q["single"]),row["checks"])
                ok = all(row["checks"].values()) and row["paired"][0]>0
                self.assertEqual(ok,row["passed"])
                flags.append(ok)
        self.assertEqual(len(flags),6)
        self.assertEqual(self.r["passed"],all(flags))
