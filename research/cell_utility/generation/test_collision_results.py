import json
import unittest
from .data import HERE


class CollisionResults(unittest.TestCase):
    def test_crosscheck(self):
        r = json.loads((HERE/"collision_results.json").read_bytes())
        raw = json.loads((HERE/"results.json").read_bytes())
        self.assertTrue(r["restored"])
        self.assertEqual(len(r["measurements"]),2)
        self.assertEqual(r["wire_bytes"],sum(12+12*v["5"]["transitions"]
              for k,v in r["distinct"].items() if k.startswith("single")))
        for name,p in r["panels"].items():
            points = p["points"]
            full = points["full"]
            self.assertEqual(len(points),13)
            self.assertAlmostEqual(full["hashed"]["loss"],raw["panels"][name]["scores"]["five"]["bps"])
            self.assertAlmostEqual(p["unseen_gain"],points["single0"]["primary"]["unseen"]-
                                   full["primary"]["unseen"])
            for k,v in p["tests"].items():
                ref = (sum(points[f"single{j}"]["primary"]["macro"] for j in range(8))/8
                       if k=="mean_single" else full[k]["macro"])
                self.assertAlmostEqual(v["delta"],ref-full["primary"]["macro"])
                self.assertEqual(v["passed"],v["adjusted"][0]>0)
            for route in (("single0","first2","first4","full"),("single7","last2","last4","full")):
                losses = [points[k]["primary"]["loss"] for k in route]
                self.assertEqual(losses,sorted(losses,reverse=True))
            self.assertEqual(p["passed"],name=="dev")
        self.assertFalse(r["passed"])
