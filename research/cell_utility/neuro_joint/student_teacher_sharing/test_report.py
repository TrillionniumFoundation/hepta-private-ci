from fractions import Fraction as F
from hashlib import sha256
import json
from unittest import TestCase

from . import evaluate as e


class Audit(TestCase):
    @classmethod
    def setUpClass(cls):
        raw = (e.tr.HERE/"selection.json").read_bytes()
        cls.lock = json.loads(raw)
        cls.digest = sha256(raw).hexdigest()
        cls.out = json.loads((e.tr.HERE/"results.json").read_bytes())

    def test_transport(self):
        d = self.lock
        self.assertEqual(d["files"],e.tr.identity())
        self.assertEqual(d["processes"],d["concurrent_requests"])
        self.assertEqual(d["checks"],48*5)
        self.assertTrue(d["reshard"]["matched"] and d["withdrawal"]["no_model"])
        self.assertEqual(d["hia_calls"],5084)
        self.assertEqual(d["hia_calls"],d["vote_vectors"]+d["reshard"]["panels"]+d["withdrawal"]["nonempty"])
        self.assertEqual(sum(a["vectors"] for a in d["rust_vote"].values()),d["vote_vectors"])
        self.assertEqual(d["wire"]["train"]["received"],48*(5*(126*4+16)+4))
        self.assertEqual(d["wire"]["reshard"]["received"],93*(126*4+16+4))

    def test_results(self):
        self.assertEqual(self.digest,self.out["training"])
        for mode,part in self.out["scores"].items():
            for count,sheet in part.items():
                n = int(count)
                ledger = sheet["ledger"]
                self.assertEqual(ledger["total"],ledger["per_device"]*48)
                self.assertEqual(ledger["total"],ledger["per_policy"]*ledger["groups"])
                if mode=="fixed_group":
                    self.assertEqual(ledger["per_policy"],2048)
                for label,v in sheet["groups"].items():
                    data = v["layers"]
                    for k,region in data.items():
                        self.assertEqual(region["assignments"],v["permutations"]*(48 if k=="all" else 16))
                        for counts in region["counts"].values():
                            self.assertEqual(sum(counts.values()),region["assignments"])
                        if n==1:
                            self.assertEqual(region["mean"]["vs_local"],"0")
                            if ledger["per_device"]==2048:
                                self.assertEqual(region["mean"]["vs_solo_2048"],"0")
                    for key,total in data["all"]["mean"].items():
                        self.assertEqual(F(total),sum(F(data[c]["mean"][key]) for c in e.d.CONDITIONS)/3)
        top = self.out["scores"]["fixed_group"]["16"]["groups"]["random"]["layers"]
        self.assertEqual(self.out["passed"],F(top["all"]["mean"]["vs_solo"])>0 and
                all(F(top[k]["mean"]["vs_solo"])>=0 for k in e.d.CONDITIONS))
