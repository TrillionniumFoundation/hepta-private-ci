from unittest import TestCase
import json
from .run import HERE,lock
from .trees import describe


class Test(TestCase):
    def test_cuts(self):
        rec = json.loads((HERE/"results.json").read_bytes())
        self.assertEqual(rec["source"],lock())
        self.assertEqual(rec["choice"],json.loads((HERE/"selection.json").read_bytes())["choice"])
        rows = rec["choice"]["graphs"]
        self.assertEqual(rows["2/7"]["count"],20160)
        self.assertEqual(rows["7/7"]["count"],262144)
        self.assertEqual(rows["2/3"]["count"],0)
        for tag,row in rec["evaluation"]["panels"].items():
            self.assertEqual(row["masks"][0],row["timely"])
            for k,v in row["frontier"].items():
                d,h = map(int,k.split("/"))
                for name in ("live","best"):
                    arm = v[name]
                    desc = describe(tuple(arm["parents"]))
                    self.assertLessEqual(max(desc["degree"]),d)
                    self.assertLessEqual(desc["depth"],h)
                    self.assertEqual(arm["gains"],[row["masks"][i] for i in desc["cuts"]])
                    self.assertEqual(min(arm["gains"]),arm["worst"])
                    self.assertLessEqual(abs(sum(arm["gains"])-7*arm["mean"]),7)
                self.assertEqual(v["live"]["parents"],rows[k]["chosen"]["parents"])
                self.assertGreaterEqual(v["gap"],0)
                self.assertLessEqual(abs(v["gap"]-v["best"]["worst"]+v["live"]["worst"]),1)
            unlimited = row["frontier"]["7/7"]["best"]["worst"]
            self.assertGreaterEqual(unlimited,max(row["tree"]["worst"],row["star"]["worst"]))
            self.assertLessEqual(unlimited,max(row["masks"][1:]))