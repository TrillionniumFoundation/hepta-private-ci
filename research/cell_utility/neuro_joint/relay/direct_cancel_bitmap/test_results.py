from unittest import TestCase
import json
from .run import HERE,lock
from .replay import GROUPS,PRICE,SIZES,arm_name
from .sketch import SEEDS,WIDTHS,TYPES


class Test(TestCase):
    def test_scoring(self):
        scale = json.loads((HERE.parent/"direct_cancel_scale/results.json").read_bytes())
        result = json.loads((HERE/"results.json").read_bytes())
        selection = json.loads((HERE/"selection.json").read_bytes())
        self.assertEqual(result["source"],lock())
        self.assertEqual(result["choice"],selection["choice"])
        self.assertEqual(result["training"],selection["training"])
        for n in SIZES:
            for group,names in GROUPS.items():
                row = result["evaluation"]["scores"][f"{n}/{group}"]
                old = scale["evaluation"]["cases"][f"0/333/{n}"][group]
                for a in ("central","dense"):
                    self.assertLessEqual(abs(row[a][0]-old["metrics"][a][0]*old["tasks"]),old["tasks"])
                    self.assertEqual(row[a][3],old["metrics"][a][4])
                self.assertEqual(row["dense"][1],0)
                self.assertEqual(row["central"][2],0)
                self.assertEqual(row["central"][5],0)
                for m in WIDTHS:
                    fees = set()
                    for mode in TYPES:
                        for seed in SEEDS:
                            k = arm_name(m,seed,mode)
                            v = row[k]
                            fees.add(v[3])
                            self.assertLessEqual(abs(v[0]+v[1]-row["dense"][0]),1)
                            self.assertLessEqual(abs(v[0]+v[2]-row["central"][0]),1)
                            extra = v[3]-row["dense"][3]
                            self.assertLessEqual(abs(v[1]-round(PRICE*extra*10**12)-v[4]),1)
                            self.assertEqual(extra%(m//8),0)
                            reports = result["training"]["reports"]
                            self.assertEqual(v[5],sum(reports[f"{n}/{p}"][k][1] for p in names))
                            self.assertEqual(v[3],sum(reports[f"{n}/{p}"][k][0] for p in names))
                    self.assertEqual(len(fees),1)
                    self.assertTrue(row["dense"][3]<=fees.pop()<=row["dense"][3]+len(names)*9*(n-1)*(m//8))
