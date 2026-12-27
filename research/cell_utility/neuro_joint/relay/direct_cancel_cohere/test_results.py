import json
from unittest import TestCase
from .run import HERE,lock


class Test(TestCase):
    def test_integrity(self):
        rec = json.loads((HERE/"results.json").read_bytes())
        old = json.loads((HERE.parent/"direct_cancel_graph/results.json").read_bytes())
        self.assertEqual(rec["source"],lock())
        self.assertEqual(rec["choice"],json.loads((HERE/"selection.json").read_bytes())["choice"])
        bills = rec["choice"]["bills"]
        panels = rec["evaluation"]["panels"]
        self.assertEqual(len(bills),36)
        self.assertEqual(set(bills),set(panels))
        for tag,bill in bills.items():
            name,order,t,method = tag.split("/")
            row = panels[tag]
            ref = old["evaluation"]["panels"]["all" if name=="full" else "unseen"+name]
            self.assertEqual(row["prior"],ref["metrics"][t]["loss"])
            self.assertEqual(row["floor"],bill["floor"])
            self.assertGreaterEqual(row["gain"],row["floor"])
            self.assertEqual(bill["up"]+bill["down"],bill["wire"])
            self.assertGreaterEqual(bill["down"],9*bill["tasks"])
            self.assertEqual(sum(row["tasks"]),bill["tasks"])
            if method=="greedy":
                self.assertEqual(bill["repeated"],0)
                self.assertLessEqual(bill["applied"],bill["positive"])
            if t=="dense":
                self.assertEqual(row["gain"],0)
                self.assertEqual(bill["positive"],0)
                self.assertEqual(bill["changed"],0)
