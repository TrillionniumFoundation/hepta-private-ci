import hashlib
import json
from pathlib import Path
import unittest


class Release(unittest.TestCase):
    def test_ledger(self):
        root = Path(__file__).resolve().parent
        read = lambda p: json.loads((root/("var_"+p+".json")).read_bytes())
        test, fit = read("eval"), read("train")
        for doc in test, fit:
            for name, digest in doc["pins"].items():
                self.assertEqual(hashlib.sha256((root/name).read_bytes()).hexdigest(), digest)
        for dom, n, m, g in (("airline",4421,2208,431),("retail",16611,8499,1324)):
            t = test[dom]
            for k in "source","folds":
                for method,record in t["all"].items():
                    for j,a in record.items():
                        self.assertEqual(a,sum(p[method][j] for p in t[k]))
            self.assertEqual(len(t["source"]),4)
            self.assertEqual(len(t["folds"]),5)
            self.assertFalse(any(t["different"].values()))
            for method, r in t["all"].items():
                self.assertEqual((r["rows"],r["tools"],r["trials"]),(n,m,g))
                self.assertEqual(m,r["selected"]+r["missed"]+r["wrong"])
                self.assertEqual(n-m,r["replies"]+r["false_call"])
                self.assertEqual(r["correct"],r["replies"]+r["selected"])
                self.assertEqual(r["invalid_reply"]+r["invalid_tool"],0)
            for i,p in enumerate(fit[dom]["parts"]):
                self.assertLess(p["bytes"]["ratio"],0.011)
                self.assertGreater(p["vocab"]["ratio"],0.39)
                for mode in ("bytes","vocab"):
                    for arm,r in p[mode]["arms"].items():
                        a,b = r["retention"]
                        self.assertEqual((a["changed"],a["rows"],b["rows"]),(0,64,136))
                        self.assertGreater(b["changed"],1)
            r = t["all"]
            self.assertEqual(r["bytes_bp"]["selected"],0)
            self.assertGreater(r["vocab_direct"]["selected"],r["bytes_direct"]["selected"])
            self.assertGreater(r["bits"]["selected"],r["vocab_variation"]["selected"])
