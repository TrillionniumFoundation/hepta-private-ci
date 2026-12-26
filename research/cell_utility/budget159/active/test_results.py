from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
from unittest import TestCase

HERE = Path(__file__).parent


class ActivePanels(TestCase):
    def test_certificates(self):
        for name,n in (("exposed",94),("results",82)):
            data = json.loads((HERE/(name+".json")).read_bytes())
            self.assertEqual(len(data["proofs"]),n)
            self.assertEqual(len({x["index"] for x in data["proofs"]}),n)
            for p in data["proofs"]:
                self.assertTrue(0<=F(p["gap"])<=F(1,10**7))
                self.assertGreaterEqual(F(p["slack"]),0)
                self.assertEqual(p["active"],sum(float.fromhex(x)>0 for x in p["dual"].values()))
                self.assertNotIn("active_miss",p)
            a = data["stats"]["active"]
            self.assertEqual((a["proposals"],a["accepted"],a["checked_archives"]),(n,n,n))
            self.assertTrue(data["passed"])
            self.assertEqual(data["overlap"]["common"],0)
            self.assertEqual(data["overlap"]["unique"],256)
            self.assertEqual(data["overlap"]["overlap_last_two"],256 if name=="exposed" else 0)
            for k,v in data["source"].items():
                self.assertEqual(sha256((HERE/k).read_bytes()).hexdigest(),v)
            for law,report in data["panels"].items():
                self.assertEqual(report["point"]["active"],report["point"]["target"])
                self.assertTrue(all(report["gates"].values()))
                self.assertGreater(report["active_minus"]["e6"]["J"][0],0)
                if name=="results":
                    self.assertEqual(report["active_minus"]["hinge"]["J"],[0.,0.])
                    self.assertEqual(report["changed"]["active"],71)

    def test_recovered(self):
        data = json.loads((HERE/"exposed.json").read_bytes())
        for k,n in (("dual",33),("hinge",34)):
            self.assertEqual([x["index"] for x in data["proofs"] if x.get(k+"_miss")],[128+n])
