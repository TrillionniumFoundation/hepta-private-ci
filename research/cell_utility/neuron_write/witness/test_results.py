from pathlib import Path
import json
import unittest


class Protected(unittest.TestCase):
    def test_failures(self):
        here = Path(__file__).parent
        r = json.loads((here/"results.json").read_bytes())
        a = json.loads((here.parent/"ceil"/"results.json").read_bytes())["banks"]["all"]["projection"]
        self.assertEqual(len(r["banks"]),54)
        self.assertEqual(r["forced"],[i for i,v in enumerate(a) if not v["passed"]])
        self.assertEqual(len(r["forced"]),17)
        self.assertEqual(r["lower"],sum(t["lower"] for t in r["banks"]))
        self.assertEqual(r["count"],sum(t["calls"] for t in r["banks"]))
        self.assertEqual(r["drop_at_least"],sum(t["drop_at_least"] for t in r["banks"]))
        self.assertEqual(r["drop_at_least"],25)
        for i,(x,t) in enumerate(zip(a,r["banks"],strict=True)):
            self.assertEqual(t["index"],i)
            self.assertEqual(t["lower"]>r["limit"],t["forced"])
            self.assertEqual(t["projection_failure"],t["forced"])
            self.assertLessEqual(t["lower"]/r["denominator"],x["near"]["sum_kl"]+1e-10)
            self.assertEqual(t["calls"],x["near"]["active"])
