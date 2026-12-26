from hashlib import sha256
from unittest import TestCase

from .report import HERE,METHODS,STAGES,read
from .codec import OVERHEAD


class Archive(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = read("results.json")

    def test_source(self):
        self.assertEqual(self.data["source"],read("source.json"))
        for k,v in self.data["source"]["code"].items():
            self.assertEqual(sha256((HERE/k).read_bytes()).hexdigest(),v)
        self.assertEqual(self.data["methods"],list(METHODS))
        self.assertEqual(self.data["stages"],list(STAGES))
        self.assertEqual(len(self.data["panels"]),12)

    def test_increment(self):
        baseline = read("../direct_plane/results.json")["panels"]
        self.assertEqual(self.data["panels"].keys(),baseline.keys())
        for k,paths in self.data["panels"].items():
            self.assertEqual(set(paths),set(METHODS))
            for method,v in paths.items():
                prior,rule = method.split("_")
                original = baseline[k][prior]
                if rule=="coarse":
                    for label in ("all","later"):
                        self.assertEqual(v[label],original[label])
                balance = 0
                changed = False
                self.assertEqual(len(v["waves"]),4)
                for a,b in zip(v["waves"],original["waves"],strict=True):
                    for field in ("root","unused","active","candidate","bounds","credit","nominal","reason"):
                        self.assertEqual(a[field],b[field])
                    eligible = b["active"] and b["nominal"]-b["fee"]>=OVERHEAD
                    self.assertEqual(a["fine"],eligible)
                    self.assertEqual(a["fee"],b["fee"]+OVERHEAD*int(eligible))
                    self.assertEqual(sum(a["bill"].values()),a["fee"])
                    self.assertLessEqual(a["fee"],b["nominal"])
                    balance += a["credit"]-a["fee"]
                    self.assertEqual(a["balance"],balance)
                    self.assertGreaterEqual(balance,0)
                    if not changed:
                        self.assertEqual(a["predictor"],b["predictor"])
                    changed = bool(a["precise"] and a["precise"][1]<0 and b["train"]==0 and rule=="tight")
                    self.assertEqual(a["new"],changed)
                    if a["precise"]:
                        lo,hi = a["precise"]
                        self.assertTrue(a["bounds"][0]<=lo<=a["candidate"]<=hi<=a["bounds"][1])
                    if changed:
                        self.assertTrue(a["train"]==a["candidate"]<0)
                    else:
                        self.assertEqual(a["model"],b["model"])
                        self.assertEqual(a["train"],b["train"])

    def test_costs(self):
        for f in ("timing.json","timing_repeat.json"):
            c = read(f)
            self.assertEqual(c["panels"].keys(),self.data["panels"].keys())
            for group in c["panels"].values():
                self.assertEqual(set(group),set(METHODS))
                for path in group.values():
                    self.assertEqual(len(path),4)
                    for i,w in enumerate(path):
                        self.assertEqual(len(w),len(STAGES))
                        totals = dict(zip(STAGES,w,strict=True))
                        self.assertTrue(all(0<=u<=v for u,v in zip(
                            totals["residual_codec"],totals["project"],strict=True)))
