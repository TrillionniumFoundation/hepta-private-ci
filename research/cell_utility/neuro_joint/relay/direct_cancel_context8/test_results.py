from hashlib import sha256
import json
from unittest import TestCase
from .run import HERE,lock
from .ledger import FEATURES,PRICES,decode,EXTRA,UNIT


class Test(TestCase):
    def test_rows(self):
        data = json.loads((HERE/"audit.json").read_bytes())
        self.assertEqual(data["source"],lock())
        rows = data["rows"]
        self.assertEqual(len(rows),8)
        for k,v in rows.items():
            self.assertEqual(len(v["points"]),4)
            for feature in FEATURES:
                m = v["loss"][feature]
                self.assertEqual(sum(v["visits"][feature]),{"all":688,"unseen":325,"side0":206,"side1":119}[k.split("/")[-1]])
                self.assertEqual([sum(r[i] for r in m) for i in range(4)],v["points"])
                if feature=="none":
                    self.assertEqual(sum(v["visits"][feature][1::2]),0)

    def test_recover(self):
        data = (HERE/"audit.json").read_bytes()
        rows = json.loads(data)["rows"]
        results = json.loads((HERE/"results.json").read_bytes())
        self.assertEqual(results["audit"],sha256(data).hexdigest())
        r = results["reports"]
        self.assertEqual(len(r),40)
        for scope in ("all","combined"):
            for feature in FEATURES:
                for label in PRICES:
                    item = r[f"{scope}/{label}/{feature}"]
                    table = decode(item["table"])
                    self.assertEqual(min(item["margins"]),item["optimum"])
                    self.assertLessEqual(item["optimum"],min(item["individual"]))
                    self.assertTrue(0<=item["strict"]<=item["nonnegative"]<=65536)
                    self.assertEqual(item["strict"]>0,item["optimum"]>0)
                    self.assertEqual(item["nonnegative"]>0,item["optimum"]>=0)
                    for k,value in zip(item["keys"],item["margins"],strict=True):
                        row = rows[k]
                        loss = sum(line[table[j]] for j,line in enumerate(row["loss"][feature]))
                        allowance = min(row["points"])*3125
                        if label in ("carry","installed"):
                            cost = row["joint"]+(EXTRA*row["panels"] if label=="carry" else 0)
                            allowance = min(3125*x+(z-cost)*(UNIT//100000)
                                            for x,z in zip(row["points"],row["standalone"],strict=True))
                        self.assertEqual(value,allowance-3125*loss)
                    if scope=="all":
                        self.assertLessEqual(item["optimum"],r[f"combined/{label}/{feature}"]["optimum"])
                self.assertEqual(r[f"{scope}/free/{feature}"],r[f"{scope}/matched/{feature}"])
                self.assertLessEqual(r[f"{scope}/carry/{feature}"]["optimum"],
                                     r[f"{scope}/installed/{feature}"]["optimum"])
