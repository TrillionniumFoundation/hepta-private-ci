from hashlib import sha256
import json
from unittest import TestCase

from .bids import FIXED,MODES,RESERVE,RESPONSE
from .lock import HERE
from .report import costs,timings


def read(name):
    return json.loads((HERE/name).read_text())


class Records(TestCase):
    def test_binding(self):
        data = read("results.json")
        self.assertEqual(data["reserve"],RESERVE)
        self.assertEqual(data["source"],read("source.json"))
        for name,digest in data["source"]["code"].items():
            self.assertEqual(digest,sha256((HERE/name).read_bytes()).hexdigest())

    def test_active(self):
        panels = read("results.json")["panels"]
        prior = read("../direct_schur/results.json")["panels"]
        self.assertEqual(set(panels),set(prior))
        for key,p in panels.items():
            self.assertEqual(set(p),{"client",*MODES})
            for root,old in enumerate(prior[key]["natural"]):
                original = p["client"][root]
                for k in ("all","later"):
                    self.assertEqual(original[k],old["methods"]["guard"][k])
                for name in MODES:
                    row = p[name][root]
                    self.assertEqual(len(row["ledger"]),4)
                    balance,retired,delayed = 0,False,False
                    for t,r in enumerate(row["ledger"]):
                        self.assertEqual(r["before"],balance)
                        self.assertEqual(r["suffix"],retired)
                        self.assertEqual(r["credit"],0 if retired else old["ledger"][t][0])
                        self.assertEqual(r["charged"],sum(r["fees"].values()))
                        self.assertEqual(r["balance"],balance+r["credit"]+r["draw"]-r["charged"])
                        self.assertGreaterEqual(r["balance"],0)
                        self.assertLessEqual(r["exposure"],7*r["peak"])
                        self.assertLessEqual(r["peak"],RESERVE[name])
                        self.assertLessEqual(r["draw"],r["exposure"])
                        if retired:
                            self.assertFalse(r["fees"] or r["take"])
                        elif r["take"]:
                            self.assertEqual(r["partial"]+r["draw"]+r["pending"],0)
                            self.assertEqual(r["fees"]["decision"],7*RESPONSE*int(name=="separate"))
                            for k,v in FIXED.items():
                                self.assertEqual(r["fees"][k],v)
                            if not delayed:
                                delta = 321 if name=="separate" else (20 if name.startswith("attached") else -8)
                                self.assertEqual(r["charged"],old["ledger"][t][2]+delta)
                        else:
                            self.assertEqual(r["charged"],r["fees"]["opening"]+7*RESPONSE)
                            self.assertGreater(r["pending"],0)
                        balance,retired,delayed = r["balance"],retired or r["draw"]>0,not r["take"]
                    if all(r["take"] for r in row["ledger"]):
                        for k in ("all","later"):
                            self.assertEqual(row[k],original[k])
        for name in ("client",*MODES):
            s,f = costs(panels.values(),name)
            self.assertEqual(s["credit"]+s["draw"],s["balance"]+s["charged"])
            self.assertEqual(s["charged"],s["consumed_bytes"]+s["denied_bytes"]+s["terminal_bytes"])
            self.assertEqual(s["take"]+s["deferred"]+s["suffix"],384)
            self.assertEqual(s["consumed"]+s["terminal"],s["take"])
            self.assertEqual(sum(f.values()),s["charged"])

    def test_clock(self):
        keys = set(read("results.json")["panels"])
        for path in ("timing.json","timing_repeat.json"):
            clock = read(path)
            self.assertEqual(set(clock["panels"]),keys)
            for name in ("client",*MODES):
                self.assertGreater(timings(clock,name)["credit"],0)
                for item in clock["panels"].values():
                    self.assertEqual(len(item["paths"][name]),8)
                    for row in item["paths"][name]:
                        self.assertTrue(all(v>=0 for v in row.values()))
