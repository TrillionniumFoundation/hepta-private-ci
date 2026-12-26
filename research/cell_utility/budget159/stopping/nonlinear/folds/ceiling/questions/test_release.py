from hashlib import sha256
from pathlib import Path
import json
import unittest

HERE = Path(__file__).resolve().parent


class Release(unittest.TestCase):
    def test_meter(self):
        v = json.loads((HERE/"questions_eval.json").read_bytes())
        lock = json.loads((HERE/"questions.json").read_bytes())
        self.assertEqual(sha256((HERE/"questions.json").read_bytes()).hexdigest(),v["selection"])
        for f,digest in lock["sources"].items():
            self.assertEqual(sha256((HERE/f).read_bytes()).hexdigest(),digest)
        for dom,n,target in (("airline",431,19),("retail",1324,69)):
            panels = v[dom]
            self.assertEqual(sum(p["trials"] for p in panels),n)
            self.assertEqual(sum(p["rows"]["1"]["policies"]["gap"]["matched"] for p in panels),target)
            for p in panels:
                previous = p["old"]["matched"]
                for k in (0,1,2,4,8):
                    r = p["rows"][str(k)]
                    self.assertTrue(previous<=r["fixed"][0]<=min(r["perfect"],r["free"][0]))
                    previous = r["fixed"][0]
                    for x in r["policies"].values():
                        self.assertTrue(0<=x["after_miss"]<=x["paid"]<=p["trials"]*k)
                        self.assertTrue(p["old"]["matched"]<=x["matched"]<=r["fixed"][0])
                        self.assertLessEqual(p["old"]["misses"]-x["misses"],x["paid"])
                self.assertEqual(p["rows"]["4"]["free"][0],p["trials"])
