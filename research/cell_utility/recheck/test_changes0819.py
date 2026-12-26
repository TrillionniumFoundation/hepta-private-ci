import json
from pathlib import Path
from unittest import TestCase
from .milestone23 import HEAD


class Checks(TestCase):
    def record(self,stem):
        return json.loads(Path(__file__).with_name(stem+".json").read_bytes())

    def test_tips(self):
        a = self.record("hepta_trees_0819")
        b = self.record("variants_0819")
        self.assertEqual(a["snapshot"],b["snapshot"])
        self.assertEqual((a["snapshot"]["count"],a["trees"],a["distinct_blob_ids"]),(5905,96093,333621))
        refs = self.record("changes0819_refs")
        self.assertEqual(refs[HEAD[:8]][1],HEAD)
        q = self.record("changes0819")
        self.assertEqual(set(refs),set(q["changes"]))
        self.assertEqual([sum(v.get(field,0) for v in q["changes"].values())
                          for field in ("paths","read","bytes","json")],[1391,1030,15270642,446])
        self.assertFalse(q["reran_peer_code"])

    def test_boundaries(self):
        q = self.record("changes0819")
        a = q["capacity"]
        self.assertLess(a["mean"]["fixed_8"]["selected"],a["mean"]["fixed_8"]["random"])
        self.assertEqual(a["wins"]["random"],2)
        self.assertEqual(a["complete"],0)
        self.assertEqual(q["host"]["events"],51493)
        for x in q["billing"].values():
            self.assertEqual(x["actions"],97850)
            self.assertEqual(sum(x["stages"]),x["bytes"])
            self.assertEqual(x["changed"],0)
        self.assertLess(max(q["transfer"].values()),0)
        r = self.record("milestone23")
        self.assertEqual((r["head"],r["entries"],r["python"]),(HEAD,66,38))
        self.assertEqual(r["actor"]["full_Actor_calls"]+r["owned"]+
                         r["event_inputs"]["actual_root_forward_calls"],0)
