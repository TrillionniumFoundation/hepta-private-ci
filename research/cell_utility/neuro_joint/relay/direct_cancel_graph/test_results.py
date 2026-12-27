from fractions import Fraction as F
from unittest import TestCase
import json
from .run import HERE,lock
from ..direct_cancel_value.replay import q
from .edges import CELLS,OFFSETS


class Test(TestCase):
    def test_checks(self):
        obj = json.loads((HERE/"results.json").read_bytes())
        evaluation = obj.pop("evaluation")
        self.assertEqual(obj,json.loads((HERE/"selection.json").read_bytes()))
        choice = obj.pop("choice")
        self.assertEqual(obj,json.loads((HERE/"fit.json").read_bytes()))
        self.assertEqual(obj["source"],lock())
        old = json.loads((HERE.parent/"direct_cancel_cells/results.json").read_bytes())
        parity = old["evaluation"]["metrics"]["none"]["all"]["rules"]
        now = evaluation["panels"]["all"]["metrics"]
        for method,reference in (("calendar","calendar"),("central","period")):
            self.assertEqual(now[method]["loss"],q(F(parity[reference]["mean_loss"])))
            self.assertEqual(now[method]["macro"],q(F(parity[reference]["account_loss"])))
            self.assertEqual(now[method]["hits"],parity[reference]["hits"]*10**12)
        self.assertEqual(choice["calls"]["details"],evaluation["audit"]["details"])
        for name,panel in obj["training"]["panels"].items():
            self.assertEqual(panel["experiment_bytes"],5152)
            self.assertEqual(sum(row["n"] for row in panel["picks"]),panel["overlap"]["validation_tasks"])
            for c,pick in enumerate(panel["picks"]):
                self.assertIn(pick["learned"],OFFSETS)
                self.assertIn(pick["optional"],CELLS)
                if pick["costs"]:
                    self.assertEqual(pick["costs"][pick["learned"]],min(pick["costs"][1:]))
                    self.assertEqual(pick["costs"][pick["optional"]],min(pick["costs"]))
            for label in ("learned","optional","large"):
                self.assertEqual(sum(panel["edges"][label]["by_sender"]),panel["costs"][label]["edges"])
            self.assertEqual(panel["costs"]["optional"],panel["costs"]["matched"])
            self.assertLessEqual(panel["labels"]["unique"],panel["labels"]["cell_unique"])
            self.assertEqual(panel["labels"]["cell_unique"],sum(sum(sum(v) for v in t.values()) for t in panel["trained"]))
        for name,details in evaluation["panels"].items():
            self.assertEqual(sum(row["tasks"] for row in details["receivers"]),details["tasks"])
            self.assertLessEqual(details["receiver_oracle"],details["oracle"])
            for label in ("learned","large","ring","random"):
                self.assertLessEqual(details["receiver_oracle"],details["metrics"][label]["loss"])
            self.assertLessEqual(abs(sum(details["single"])-7*details["metrics"]["random"]["loss"]),7)
            self.assertEqual(details["single"][0],details["metrics"]["ring"]["loss"])
            for row in details["metrics"].values():
                self.assertTrue(all(sum(v)==details["accounts"] for v in row["paired"].values()))
