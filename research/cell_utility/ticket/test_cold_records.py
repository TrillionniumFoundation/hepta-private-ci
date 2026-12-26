import json
import unittest

from .score import HERE


class ColdRecords(unittest.TestCase):
    def test_all_arms(self):
        scores = json.loads((HERE/"cold.json").read_bytes())
        costs = json.loads((HERE/"cold_cost.json").read_bytes())
        models = json.loads((HERE/"fixed.json").read_bytes())
        self.assertEqual(set(scores), {"41","83","127"})
        for seed,s in scores.items():
            z = s["prefixes"]
            self.assertEqual(set(map(int,z)), set(range(1,17)))
            self.assertEqual(len(z["1"]), 9)
            for k,v in s["prequential"]["scores"].items():
                a = [z[str(i)][k] for i in range(1,16)]
                self.assertEqual((v["rows"],v["calls"],v["steps"]), (17681,63347,176861))
                for t in v:
                    self.assertEqual(sum(x[t] for x in a), v[t])
                self.assertEqual(v["correct"],v["steps"]-v["calls"]-v["false_calls"]+v["api_correct"])
                paths = s["charges"][k]
                self.assertEqual(len(paths), len(set(paths)))
                self.assertEqual(costs[seed]["total"][k],
                                 [sum(costs[seed]["raw"][p][j] for p in paths) for j in range(2)])
            for i in (1,2,4,8,16):
                a = z[str(i)]
                self.assertEqual(a["hybrid"], a["periodic"])
                self.assertEqual(a["initial"]["digest"], z["1"]["initial"]["digest"])
                self.assertEqual(a["frozen"]["digest"], z["1"]["frozen"]["digest"])
            for k,ref in (("full","bp"),("direct","direct")):
                self.assertEqual(z["16"][k]["digest"],models["all_16_"+seed+"_"+ref])
            for arm,baseline in (("increment","frozen"),("hybrid","periodic"),("frozen","initial")):
                record = s["prequential"]["change"][arm]
                self.assertEqual(record["files"],[z[str(i)][arm]["complete"]-z[str(i)][baseline]["complete"]
                                                  for i in range(1,16)])
                self.assertEqual(record["gained"]-record["lost"],sum(record["files"]))
