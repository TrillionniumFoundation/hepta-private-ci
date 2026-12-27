import json
from unittest import TestCase
from .run import HERE,lock
from .replay import PRICE,CHARGES,AMOUNTS


class Test(TestCase):
    def test_comparisons(self):
        prior = json.loads((HERE.parent/"direct_cancel_allowance/results.json").read_bytes())
        result = json.loads((HERE/"results.json").read_bytes())
        self.assertEqual(result["source"],lock())
        self.assertEqual(result["choice"],json.loads((HERE/"selection.json").read_bytes())["choice"])
        for tag,row in result["evaluation"]["panels"].items():
            old = prior["evaluation"]["panels"][tag]
            self.assertEqual(row["controls"],old["controls"])
            n = 2 if tag.endswith("unseen") else 1
            for name,plan in row["rules"].items():
                direction,s = name.split("/")
                self.assertEqual(plan["wire"],828*n+(old["faults"]["ok"]["all"][2] if int(s) else 0))
                self.assertEqual(plan["metrics"]["fine/0"][0],row["controls"][direction+"/local"])
                for policy,metrics in plan["metrics"].items():
                    if "/" in policy:
                        budget = AMOUNTS[int(policy.split("/")[1])]
                        self.assertLessEqual(metrics[1],round(budget*10**12))
                    for form,j in (("ring",3),("dense",9)):
                        extra = plan["wire"]-n*CHARGES[form]
                        self.assertGreater(extra,0)
                        self.assertEqual(plan["surcharge"][form],extra)
                        self.assertLessEqual(abs(row["controls"][form+"/local"]-metrics[0]-metrics[j]),1)
                        self.assertLessEqual(abs(metrics[j]-metrics[j+1]-round(PRICE*extra*10**12)),1)
                        self.assertEqual(sum(metrics[j+2:j+5]),8*n)
            a = row["rules"]["ring/0"]["metrics"]
            b = row["rules"]["dense/0"]["metrics"]
            self.assertEqual(a["half"][0],b["half"][0])
            self.assertEqual(a["proposal"][9],0)
            self.assertEqual(b["proposal"][3],0)