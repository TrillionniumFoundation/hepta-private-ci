import json
from pathlib import Path
from unittest import TestCase
from ...scope.convert import identity
from .limit import bounds

HERE = Path(__file__).parent


class Frontiers(TestCase):
    def test_performance(self):
        x = json.loads((HERE/"results.json").read_bytes())
        parent = json.loads((HERE.parent/"results.json").read_bytes())
        self.assertEqual(x["parent"],identity(parent))
        self.assertEqual(x["stats"],dict(queries=36864,projected=5953,near_active=105))
        for mode,r in x["results"].items():
            a = r["limits"]
            s = [int(k) for k,n in a["multiplicity"].items() for _ in range(n)]
            for k,v in bounds(s,15792).items():
                self.assertEqual(a[k],v)
            self.assertEqual(a["min_edges"],2254 if mode=="diffuse" else 626)
            self.assertEqual(a["oracle_with_budget"],1755 if mode=="diffuse" else 2557)
            self.assertEqual(a["target"],2430)
            self.assertEqual(a["feasible"],mode!="diffuse")
            for name,row in r["protocols"].items():
                z = row["total"]
                self.assertEqual((z["fresh"],z["near"]),(16200,26880))
                self.assertEqual(row["all_bytes"],z["bytes"]+z["directory"])
                self.assertGreaterEqual(z["bytes"],24*z["queries"])
                self.assertLessEqual(row["max_fresh_kl"],.005)
                self.assertGreaterEqual(row["min_fresh_kept"],.95)
                if name.startswith("full_") and mode!="diffuse":
                    self.assertTrue(row["within"])
                if mode=="diffuse":
                    self.assertFalse(row["within"])
            self.assertEqual(r["protocols"]["full_2"]["total"]["remote_routed"],780 if mode=="diffuse" else 2553)
