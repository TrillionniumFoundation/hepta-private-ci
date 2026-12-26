from unittest import TestCase
from .grid import HERE,choose,qualify,gate
import json


class Records(TestCase):
    def test_ledger(self):
        def read(k):
            return json.loads((HERE/(k+".json")).read_bytes())
        data,lock,ref = map(read,("grid_score","grid_lock","entry_score"))
        self.assertEqual(set(data),set(lock))
        for seed,n in zip(("41","83","127"),(24,5,7),strict=True):
            a = lock[seed]
            rows = a["rows"]
            self.assertEqual(len(rows),200)
            self.assertEqual(sum(r["accepted"] for r in rows),n)
            self.assertEqual(len({tuple(r["policy"][:4]) for r in rows}),200)
            for row in rows:
                self.assertEqual(row["accepted"],qualify(row,a["bp6"],a["baseline"]))
            self.assertEqual(choose(rows),a["winners"])
            for name,j in a["winners"].items():
                r = data[seed][name]
                self.assertEqual((r["id"],r["policy"]),(j,rows[j]["policy"]))
                checks = gate(dict(main=r,**{k:ref[seed]["scores"][k] for k in ("closed","bp6","bp8")}))
                self.assertEqual(checks,r["checks"])
                self.assertEqual(r["passed"],rows[j]["accepted"] and all(checks.values()))
                self.assertEqual(r["observed"]["all"]["complete"],r["feedback"]["all"]["complete"])
            self.assertEqual(data[seed]["main"]["passed"],seed=="83")
            self.assertFalse(data[seed]["direct"]["calibrated"])
            self.assertEqual(data[seed]["direct"]["feedback"],data["41"]["direct"]["feedback"])
