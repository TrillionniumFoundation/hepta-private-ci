from hashlib import sha256
from unittest import TestCase

from .report import HERE,KINDS,STAGES,read
from .wire import EXTRA


class Archive(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = read("results.json")

    def test_binding(self):
        self.assertEqual(self.data["source"],read("source.json"))
        for k,v in self.data["source"]["code"].items():
            self.assertEqual(sha256((HERE/k).read_bytes()).hexdigest(),v)
        self.assertEqual(self.data["methods"],list(KINDS))
        self.assertEqual(self.data["stages"],list(STAGES))
        self.assertEqual(len(self.data["panels"]),12)

    def test_comparison(self):
        old = read("../direct_bitstar/results.json")["panels"]
        costs = read("../direct_cache/results.json")["panels"]
        for key,cases in self.data["panels"].items():
            self.assertEqual(set(cases),set(KINDS))
            prior = old[key][0]["cycle"]
            plain = cases["plain"]
            raw = costs[key][0]["cycle"]["paths"]["normal"]["absolute"]["fees"]
            for split in ("all","later"):
                self.assertEqual(plain[split],cases["matched"][split])
                self.assertEqual(prior[split]["shared"],plain[split])
            for mode,entry in cases.items():
                balance = 0
                self.assertEqual(len(entry["waves"]),4)
                for i,(base,v) in enumerate(zip(plain["waves"],entry["waves"],strict=True)):
                    self.assertEqual(v["root"],i)
                    self.assertEqual(v["unused"],i==3)
                    self.assertEqual(v["nominal"],prior["ledger"][i][3])
                    self.assertEqual(v["credit"],prior["ledger"][i][2])
                    eligible = mode!="plain" and i>0 and v["nominal"]-raw[i]>=EXTRA
                    self.assertEqual(v["active"],eligible)
                    self.assertEqual(v["fee"],raw[i]+EXTRA*int(eligible))
                    self.assertEqual(sum(v["bill"].values()),v["fee"])
                    self.assertEqual(v["bill"]["final"],7*(52+4*int(eligible)))
                    self.assertEqual(v["bill"]["reply"],7*(47+31*int(eligible)))
                    balance += v["credit"]-v["fee"]
                    self.assertEqual(v["balance"],balance)
                    self.assertGreaterEqual(balance,prior["ledger"][i][4])
                    self.assertTrue(v["train"]<=0)
                    if v["reason"]=="accepted":
                        self.assertTrue(eligible and v["train"]<0)
                        self.assertEqual(v["train"],v["candidate"])
                        self.assertLess(v["bounds"][1],0)
                    else:
                        self.assertEqual(v["model"],base["model"])
                        self.assertEqual(v["train"],0)
                    if v["bounds"]:
                        self.assertTrue(v["bounds"][0]<=v["candidate"]<=v["bounds"][1])
                    if i==0 or entry["waves"][i-1]["reason"]!="accepted":
                        self.assertEqual(v["predictor"],base["predictor"])

    def test_timing(self):
        for f in ("timing.json","timing_repeat.json"):
            clocks = read(f)
            self.assertEqual(set(clocks["panels"]),set(self.data["panels"]))
            for cases in clocks["panels"].values():
                self.assertEqual(set(cases),set(KINDS))
                for path in cases.values():
                    self.assertEqual(len(path),4)
                    for ticks in path:
                        self.assertEqual(len(ticks),len(STAGES))
                        self.assertTrue(all(x>=0 and y>=0 for x,y in ticks))
