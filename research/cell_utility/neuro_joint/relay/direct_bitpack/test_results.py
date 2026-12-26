from hashlib import sha256
import json
from unittest import TestCase

from ..direct_moments.replay import KINDS,REPEATS,schedule
from .codec import METHODS,NATIVE
from .lock import HERE
from .report import ledger,samples,setup,threshold


class Archive(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((HERE/"results.json").read_text())

    def test_binding(self):
        source = json.loads((HERE/"source.json").read_text())
        self.assertEqual(self.data["source"],source)
        self.assertEqual(self.data["methods"],list(METHODS))
        self.assertEqual(self.data["kinds"],list(KINDS))
        self.assertEqual(len(self.data["panels"]),12)
        for k,h in source["code"].items():
            self.assertEqual(h,sha256((HERE/k).read_bytes()).hexdigest())
        self.assertEqual(source["images"]["tests"]["bit_offsets"],list(range(8)))

    def test_billing(self):
        prior = json.loads((HERE/"../direct_moments/results.json").read_text())["panels"]
        for key,p in self.data["panels"].items():
            self.assertEqual(len(p["waves"]),4)
            for kind in KINDS:
                plan = []
                for w,old in zip(p["waves"],prior[key]["waves"],strict=True):
                    for m in ("legacy","pair"):
                        self.assertEqual(w["bills"][kind][m],old["bills"][kind][m])
                    lengths = []
                    for row in w["frames"][kind]:
                        self.assertEqual(row[2:],[row[-1]]*3)
                        length,op = row[-1]
                        self.assertTrue(171<=length<=343)
                        self.assertEqual(op,107)
                        lengths.append(length)
                    self.assertEqual(len(lengths),8)
                    credits = [v[0] for v in old["reference"]]
                    total,r = divmod(sum(credits),7)
                    self.assertFalse(r)
                    expected = []
                    for root,credit in enumerate(credits):
                        short = sum(lengths[k]>total-credits[k] for k in range(8) if k!=root)
                        fee = sum(lengths)-lengths[root]+1925+63*(kind=="prefix")+45*short
                        expected.append([credit,fee,short])
                    for mode in METHODS[2:]:
                        self.assertEqual(w["bills"][kind][mode],expected)
                    plan.append([v[:2] for v in expected])
                for mode in METHODS[2:]:
                    self.assertEqual(p["status"][kind][mode],schedule(plan))
        for kind in KINDS:
            for m in NATIVE:
                self.assertEqual(ledger(self.data,kind,m),ledger(self.data,kind,"python"))

    def test_threshold(self):
        self.assertEqual(threshold(-1,-8000),("above",1.))
        self.assertEqual(threshold(1,8000),("below",1.))
        self.assertEqual(threshold(-1,0),"none")
        self.assertEqual(threshold(0,-1),"all")
        self.assertEqual(threshold(1,-1),"all")
        self.assertEqual(threshold(0,0),"none")

    def test_clock(self):
        for name in ("timing.json","timing_repeat.json"):
            clock = json.loads((HERE/name).read_text())
            self.assertEqual(set(clock["panels"]),set(self.data["panels"]))
            for kind in KINDS:
                for m in METHODS:
                    for j in range(2):
                        self.assertEqual(setup(clock,m,j)>0,m in NATIVE)
                    values = samples(clock,kind,m)
                    self.assertEqual(len(values),384)
                    self.assertTrue(all(len(t)==REPEATS and all(len(q)==8 and min(q)>=0 for q in t)
                                        for t in values))
