import unittest
from fractions import Fraction as F
from .report import read
from .force import RULES,STATE


class Test(unittest.TestCase):
    def test_bounds(self):
        train,held = read()
        for study in (train,held):
            for d,x in study.items():
                n = x["groups"]
                self.assertEqual(set(x["rules"]),set(RULES))
                for name,item in x["rules"].items():
                    fit = item["optimum"]
                    self.assertEqual(min(item["orders"].values()),fit["minimum"])
                    self.assertTrue(n<=fit["pointwise"]<=fit["adapt"]<=fit["minimum"]<=3*n)
                    self.assertEqual(fit["table_bytes"],1+4*len(fit["table"]))
                    if "deployed" in item:
                        for label,row in item["deployed"].items():
                            bound = "adapt" if label=="adaptive" else "minimum"
                            self.assertLessEqual(fit[bound],row["calls"])

    def test_cost(self):
        train,held = read()
        for d,x in held.items():
            n = x["groups"]
            for name,r in x["rules"].items():
                for label,v in r["deployed"].items():
                    if label!="eager":
                        self.assertEqual(sum(v.get("count/"+str(i),0) for i in (1,2,3)),n)
                        self.assertEqual(sum(i*v.get("count/"+str(i),0) for i in (1,2,3)),v["calls"])
                    self.assertEqual(v["dispatch"],v["calls"])
                    self.assertEqual(v["metadata"],3*v["calls"])
                    self.assertEqual(v["replies"],v["calls"])
                    queries = v.get("query",0)
                    if name not in STATE:
                        self.assertEqual(queries,0)
                    self.assertEqual(v["exact_bytes"],5*v["calls"]+5*queries+v.get("delta",0))
                    self.assertEqual(v["proxy_bytes"],5*v["calls"]+33*queries)
                    rates = r["ceilings"][label]
                    self.assertEqual(F(rates["byte"])*v["exact_bytes"],r["gain"])
                    if rates["extra"]:
                        self.assertEqual(F(rates["call"])*rates["extra"],r["gain"])
