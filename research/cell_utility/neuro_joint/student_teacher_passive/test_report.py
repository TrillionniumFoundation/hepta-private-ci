from fractions import Fraction as F
import json
from unittest import TestCase

from . import evaluate as e


class Report(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sheet = json.loads((e.HERE/"results.json").read_bytes())

    def test_grounding(self):
        sheet = self.sheet
        self.assertEqual(sheet["files"],e.identity())
        self.assertEqual(sheet["passed"],all(all(x.values()) for x in sheet["criteria"].values()))
        for mode in e.obs.MODES:
            self.assertEqual(sheet["checks"][mode],8385)
            channel = sheet["observations"][mode]
            self.assertEqual(channel["bounds"]["vertices"],81)
            self.assertEqual(channel["bounds"]["high"],"1/96")
            self.assertEqual(channel["complete"]["ambiguous"],2)
            self.assertEqual(channel["capture"]["network"],0)
            self.assertEqual(channel["capture"]["events"],3024)

    def test_power(self):
        for radius,options in self.sheet["power"].items():
            t,f = [options[m] for m in e.obs.MODES]
            for k,test in t["grid"].items():
                self.assertLessEqual(F(test["randomized"]),F(f["grid"][k]["randomized"]))
                self.assertLessEqual(F(test["strict"]),F(test["randomized"]))
            for row in options.values():
                for goal,summary in row["minimum"].items():
                    self.assertLess(F(summary["previous"]),F(goal))
                    self.assertGreaterEqual(F(summary["at"]),F(goal))

    def test_cost(self):
        for sample,cost in self.sheet["cost"].items():
            a,b = [cost[m] for m in e.obs.MODES]
            self.assertEqual(F(a["fee"]),0)
            self.assertEqual(F(b["fee"]),0)
            self.assertEqual(F(b["local_bytes"])-F(a["local_bytes"]),128)
            for rule,policies in self.sheet["results"][sample].items():
                self.assertEqual(len(policies),10)
                for method,current in policies.items():
                    base = policies["trajectory/"+method.split("/")[1]]
                    for key in ("short","long"):
                        actual = F(current["per_event_room"][key])
                        expected = (F(current[key])-F(base[key]))/128
                        self.assertLess(abs(actual-expected),F(2,10**12))
