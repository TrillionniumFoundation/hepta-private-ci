import unittest
from statistics import median
from .fit import HERE,read,pins


class Release(unittest.TestCase):
    def test_receipts(self):
        a,b = [read(HERE,n+"fit.json") for n in ("","replica_")]
        self.assertEqual(a["nodes"],b["nodes"])
        for fit in (a,b):
            self.assertEqual(fit["inputs"],pins())
            self.assertEqual(fit["seed"],(HERE/"train.txt").read_text().strip())
            self.assertEqual(sum(n["counts"]["submitted"] for n in fit["nodes"]),16384)
            self.assertEqual(len(fit["heads"]),6)
            for key,head in fit["heads"].items():
                self.assertEqual(head["removed"],8)
                self.assertLess(head["max_removed"],1e-9)
                self.assertLess(head["increment_error"],1e-9)
                for result in head["objective"].values():
                    self.assertLessEqual(result["difference"],result["gap_upper"]+1e-8)
        for name,err in read(HERE,"weight_differences.json").items():
            k,v=name.rsplit("_",1)
            da,db = [fit["heads"][k]["objective"][v]["digest"] for fit in (a,b)]
            self.assertEqual(da==db,err==0)
            self.assertLess(err,5e-15)

    def test_comparison(self):
        r = read(HERE,"result.json")
        self.assertEqual(r["seed"],(HERE/"test.txt").read_text().strip())
        self.assertEqual(r["primary"],"d49_n16384_direct")
        for arm in r["panel"].values():
            self.assertEqual(len(arm),20)
            for k,v in arm.items():
                self.assertEqual(v["completion"],1)
                self.assertEqual(v["vs_e6"]["delta"]["calls"],0)
                for ref in ("vs_e6","vs_bp"):
                    if ref not in v:
                        continue
                    u = v[ref]
                    d = u["delta"]
                    self.assertAlmostEqual(d["J"],d["mean"]-d["pooled_CVaR95"]/4)
                    self.assertEqual(u["passes"],d["J"]>=0 and (ref!="vs_e6" or d["J"]>0)
                                     and d["mean"]>=0 and d["pooled_CVaR95"]<=0)
        primary = r["panel"]["independent"][r["primary"]]
        self.assertTrue(primary["vs_e6"]["passes"])
        self.assertFalse(primary["vs_bp"]["passes"])
        self.assertFalse(r["panel"]["learned"][r["primary"]]["vs_e6"]["passes"])

    def test_clocks(self):
        for file in ("times.json","replica_times.json"):
            v = read(HERE,file)["heads"]["d49_n16384"]
            for order in ("forward","reverse"):
                rows = v[order]
                for t in rows.values():
                    self.assertEqual(len(t["ns"]),7)
                    self.assertEqual(t["median"],median(t["ns"]))
                self.assertLess(rows["bp1"]["median"],rows["direct"]["median"])
                self.assertLess(rows["direct"]["median"],rows["bp128"]["median"])
