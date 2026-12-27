import json,unittest
from .run import HERE,lock
from .task import METHODS


class TestResults(unittest.TestCase):
    def test_counts(self):
        obj = json.loads((HERE/"results.json").read_bytes())
        data = obj.pop("evaluation")
        self.assertEqual(obj,json.loads((HERE/"fit.json").read_bytes()))
        self.assertEqual(obj["source"],lock())
        model = obj["model"]
        self.assertEqual(model["training"]["distinct"],sum(q[1] for q in model["rates"].values()))
        self.assertTrue(all(0<=k<=n for k,n in model["rates"].values()))
        sample = data["rows"]["all"]
        self.assertEqual(sample["tasks"]+model["training"]["details"],2000)
        for level in ("number/","pair/"):
            for k in sample:
                self.assertEqual(sample[k],sum(row.get(k,0) for label,row in data["rows"].items()
                                                if label.startswith(level) or label=="unavailable"))
        self.assertTrue(data["distinct_overlap"]<=min(data["distinct"],model["training"]["distinct"]))
        for tag,row in data["rows"].items():
            self.assertEqual(sum(row.get("target/"+v,0) for v in ("confirm","refer","decline")),row["valid"])
            self.assertEqual(row["valid"]+row.get("target/abstain",0),row["tasks"])
            info = data["accounts"][tag]
            self.assertEqual(sum(int(k)*v for k,v in info["tasks"].items()),row["tasks"])
            self.assertLessEqual(info["count"],167)
            for m in METHODS:
                self.assertEqual(row[m+"/details"],row["tasks"])
                self.assertEqual(row[m+"/queries"],row[m+"/first"]+row[m+"/more"])
                self.assertEqual(row.get(m+"/hits",0),row["valid"])
                self.assertEqual(row.get(m+"/valid_queries",0)-row["min_valid_queries"],row.get(m+"/gap",0))
                self.assertLessEqual(row[m+"/queries"],row["status_audit"])
                self.assertEqual(row[m+"/abstain"]+row.get(m+"/unsupported_decision",0),
                                 row.get("target/abstain",0))
                record = info["by_method"][m]
                self.assertEqual(sum(record[k] for k in ("equal","fitted_cheaper","fitted_costlier")),info["valid"])
