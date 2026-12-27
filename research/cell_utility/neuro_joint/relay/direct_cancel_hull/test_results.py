from unittest import TestCase
import json
from .run import HERE,lock


class Test(TestCase):
    def test_ledger(self):
        rec = json.loads((HERE/"results.json").read_bytes())
        prior = json.loads((HERE.parent/"direct_cancel_cohere/results.json").read_bytes())
        self.assertEqual(rec["source"],lock())
        self.assertEqual(rec["choice"],prior["choice"])
        self.assertEqual(rec["training"],prior["training"])
        for name,r in rec["evaluation"].items():
            key = name+"/batch/ring/greedy"
            self.assertEqual(sum(r["phases"].values()),r["components"])
            self.assertLessEqual(r["unresolved"],r["unresolved_tasks"])
            self.assertLessEqual(r["unresolved_tasks"],r["tasks"])
            self.assertEqual(r["lower"],prior["evaluation"]["panels"][key]["floor"])
            self.assertEqual(r["wire"],prior["choice"]["bills"][key]["wire"])
            self.assertLessEqual(r["lower"],r["upper"])
            self.assertLessEqual(r["upper"],r["dense_upper"])
            if not r["unresolved"]:
                self.assertTrue(r["sharp"])
            if r["sharp"]:
                self.assertEqual(r["gap"],0)
