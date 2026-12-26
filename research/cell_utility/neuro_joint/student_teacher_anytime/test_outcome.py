from fractions import Fraction as F
from hashlib import sha256
import json
from unittest import TestCase

from . import evaluate as e


class Outcome(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.certificate = json.loads((e.t.HERE/"certificate.json").read_bytes())
        cls.training = json.loads((e.t.HERE/"selection.json").read_bytes())
        cls.report = json.loads((e.t.HERE/"results.json").read_bytes())

    def test_identity(self):
        self.assertEqual(self.training["files"],e.t.identity())
        self.assertEqual(self.report["training"],sha256((e.t.HERE/"selection.json").read_bytes()).hexdigest())
        self.assertEqual(self.training["seed"],e.t.trial_seed()[1])
        self.assertEqual(self.certificate["bytes"],132*3024*6)
        for channel in self.certificate["audit"]["modes"].values():
            self.assertEqual(len(channel["moments"]),132)
            for x,y in channel["moments"]:
                self.assertGreaterEqual(F(x),F(y))
                self.assertEqual(e.a.Q0*F(x)+(1-e.a.Q0)*F(y),1)

    def test_billing(self):
        for mode,bill in self.training["meter"].items():
            self.assertEqual(bill["events"],48*16*512)
            self.assertEqual(e.billing(bill),self.report["billing"][mode])
            self.assertEqual(sum(bill["observed"].values()),bill["events"]*8)
            self.assertEqual(bill["network_bytes"],0)

    def test_learners(self):
        primary = []
        for mode,rows in self.report["results"].items():
            self.assertEqual(len(rows),36)
            for key,x in rows.items():
                self.assertEqual(x["positions"],768)
                self.assertEqual(x["adopted"],x["better"]+x["nonpositive"])
                self.assertLessEqual(x["worse"],x["nonpositive"])
                self.assertEqual(F(x["net"]),F(x["base"])+F(x["delta"]))
                self.assertEqual(F(x["future_2048"]),2048*F(x["delta"]))
                if key.endswith("/ever"):
                    terminal = rows[key[:-4]+"terminal"]
                    lost = x["times"]["reverted"] if x["times"] else 0
                    self.assertEqual(x["adopted"]-lost,terminal["adopted"])
            m = rows["reactive/trajectory/512/ever"]
            primary.append(F(m["delta"])>0 and m["error_panels"]==0)
        self.assertEqual(self.report["passed"],all(primary))
