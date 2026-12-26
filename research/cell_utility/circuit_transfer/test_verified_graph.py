import unittest
import json
import os
from fractions import Fraction as F
import verified_graph as v


def read(s):
    return json.loads((v.HERE/("verified_"+s+".json")).read_bytes())


class Recheck(unittest.TestCase):
    def test_conflicts(self):
        rows = read("audit")
        self.assertEqual([r["id"] for r in rows if r["complete"] and not r["accepted"]],[1,2,39])
        self.assertEqual(sum(r["rows"] for r in rows if r["accepted"]),22100)
        self.assertEqual((rows[39]["resolved"],F(rows[39]["declared_percent"])),(0,F(348,5)))

    def test_held(self):
        for k,v0 in read("result").items():
            d = read(k)
            self.assertEqual(v0,d["total"])
            self.assertTrue(set(d["clients"]).isdisjoint({1,2,39,40,52,54}))
            if k.startswith("transfer"):
                self.assertEqual(len(d["clients"]),10)
                self.assertNotIn(47,d["clients"])
            self.assertEqual(sum(F(r["edge_effect"]) for r in d["by_client"]),F(v0["edge_effect"]))
            self.assertEqual(sum(r["calls_delta"] for r in d["by_client"]),v0["calls_delta"])

    @unittest.skipUnless(os.getenv("MATRIX"),"public snapshots")
    def test_rerun(self):
        audit,panels = v.validate(os.environ["MATRIX"])
        self.assertEqual(audit,read("audit"))
        plan = v.plan(panels,v.split)
        self.assertEqual(plan,read("lock"))
        result = v.run(panels,plan,v.split)
        for k,r in result.items():
            self.assertEqual(json.loads(json.dumps(r,default=str)),read(k))
