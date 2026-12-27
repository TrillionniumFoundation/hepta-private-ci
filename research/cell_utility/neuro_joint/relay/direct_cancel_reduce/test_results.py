import json
from unittest import TestCase
from .run import HERE,lock
from .tree import STYLES,WEIGHTS


class Test(TestCase):
    def test_equal(self):
        data = json.loads((HERE/"results.json").read_bytes())
        ev = data.pop("evaluation")
        self.assertEqual(data,json.loads((HERE/"selection.json").read_bytes()))
        data.pop("choice")
        self.assertEqual(data,json.loads((HERE/"fit.json").read_bytes()))
        self.assertEqual(data["source"],lock())
        old = json.loads((HERE.parent/"direct_cancel_graph/results.json").read_bytes())
        self.assertEqual(old["evaluation"]["audit"],ev["audit"])
        self.assertEqual(old["choice"]["calls"]["details"],ev["audit"]["details"])
        for name,panel in data["training"]["panels"].items():
            for x in panel["selected"]:
                for style in STYLES:
                    trial = x[style]
                    if trial["costs"]:
                        self.assertEqual(trial["costs"][list(map(str,WEIGHTS)).index(trial["weight"])],min(trial["costs"]))
            for rows in panel["reports"].values():
                self.assertEqual(len(rows),8)
                self.assertTrue(all(r["wire"]==644 and max(r["by_peer"])==276 for r in rows))
        for name,panel in ev["panels"].items():
            baseline = old["evaluation"]["panels"][name]
            metrics = panel["metrics"]
            self.assertEqual(metrics["raw/0"],metrics["norm/0"])
            for tag,ref in (("raw/0","local"),("raw/1","dense")):
                prev = baseline["metrics"][ref]
                for field in ("loss","macro"):
                    self.assertEqual(metrics[tag][field],prev[field])
                for field in ("false","hits"):
                    self.assertEqual(metrics[tag][field]*10**12,prev[field])
            for style in STYLES:
                for rule in [style]+[style+"/"+str(w) for w in WEIGHTS]:
                    self.assertLessEqual(panel["oracle"][style],metrics[rule]["loss"])
            self.assertEqual(sum(r["tasks"] for r in panel["receivers"]),panel["tasks"])
            for counts in panel["comparisons"].values():
                self.assertEqual(sum(counts),sum(r["tasks"]>0 for r in panel["receivers"]))
