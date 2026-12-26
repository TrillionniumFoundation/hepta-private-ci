from collections import Counter
from hashlib import sha256
import json
from math import comb
from unittest import TestCase

from .lock import HERE
from .replay import FIELDS
from .report import costs,ledger,timing
from .schedule import EXTRA,REGIMES,RULES


def read(path):
    return json.loads((HERE/path).read_text())


class Results(TestCase):
    def test_binding(self):
        data = read("results.json")
        self.assertEqual(data["source"],read("source.json"))
        self.assertEqual(data["rules"],list(RULES))
        self.assertEqual(data["fields"],list(FIELDS))
        for k,h in data["source"]["code"].items():
            self.assertEqual(h,sha256((HERE/k).read_bytes()).hexdigest())

    def check_path(self,start,reg,rule,case,base):
        active,seen = set(),set()
        pressure = Counter()
        before = virtual = 0
        stopped = False
        root = start
        data = ledger(case)
        self.assertEqual(len(data),4)
        for t,r in enumerate(data):
            self.assertEqual(r["root"],root)
            self.assertEqual(r["suffix"],int(stopped))
            if stopped:
                self.assertFalse(r["take"] or r["credit"] or r["paid"])
            else:
                seen.add(root)
                pressure[root] += r["paid"]
                self.assertGreaterEqual(r["credit"],r["common"])
                self.assertGreaterEqual(r["ceiling"],r["need"])
                self.assertEqual(r["take"],int(virtual+r["common"]>=r["ceiling"]))
                if reg=="natural":
                    self.assertEqual(r["credit"],r["common"])
                    self.assertEqual(r["charge"],r["paid"])
                if r["take"]:
                    self.assertEqual(r["paid"],r["need"])
                    self.assertEqual(r["charge"],r["ceiling"])
                    self.assertEqual(r["pending"]+r["draw"]+r["deficit"],0)
                    if rule in ("fixed","plain") or t==3:
                        self.assertEqual(r["next"],root)
                    else:
                        self.assertNotIn(r["next"],active|{root})
                    active.add(root)
                else:
                    self.assertEqual(r["next"],root)
                    self.assertGreater(r["pending"],0)
                self.assertGreaterEqual(r["balance"],r["virtual"])
                self.assertLessEqual(r["draw"],147)
            self.assertEqual(r["balance"],before+r["credit"]+r["draw"]-r["paid"])
            self.assertEqual(r["virtual"],virtual+r["common"]+r["deficit"]-r["charge"])
            before,virtual,root = r["balance"],r["virtual"],r["next"]
            stopped |= bool(r["deficit"])
        self.assertEqual(case["roots"],len(active))
        self.assertEqual(case["active"],28-comb(8-len(active),2))
        self.assertEqual(case["edges"],28-comb(8-len(seen),2))
        self.assertEqual(case["peak"],max(pressure.values()))
        self.assertTrue(case["peak"]<=case["endpoint"]<=sum(pressure.values()))
        if rule in ("fixed","plain") and all(r["take"] for r in data):
            self.assertEqual(case["all"],base["all"])
            self.assertEqual(case["later"],base["later"])
        for past,current in case.get("margins",()):
            self.assertTrue(past>=0 if rule=="price" else past<=0)
            self.assertIs(type(current),int)

    def test_paths(self):
        data = read("results.json")["panels"]
        old = read("../direct_schur/results.json")["panels"]
        self.assertEqual(set(data),set(old))
        for k,p in data.items():
            common = set()
            for reg,modes in p.items():
                for i,base in enumerate(p["natural"]["incremental"]):
                    self.assertEqual(base,old[k]["natural"][i]["methods"]["guard"])
                    for mode,paths in modes.items():
                        if mode=="incremental":
                            continue
                        case = paths[i]
                        self.check_path(i,reg,mode,case,base)
                        if reg=="common":
                            common.add(tuple((r["common"],r["ceiling"],r["virtual"],r["charge"],r["take"])
                                             for r in ledger(case)))
            self.assertEqual(len(common),1)
            for a,b in zip(p["natural"]["plain"],p["natural"]["fixed"],strict=True):
                for x,y in zip(ledger(a),ledger(b),strict=True):
                    if not x["suffix"] and not y["suffix"]:
                        self.assertEqual(x["need"]+EXTRA,y["need"])
        for reg in REGIMES:
            for mode in RULES:
                amounts = costs([c for p in data.values() for c in p[reg][mode]])
                self.assertEqual(amounts["credit"]+amounts["draw"],amounts["balance"]+amounts["paid"])
                self.assertEqual(amounts["confirmed"]+amounts["deferred"]+amounts["suffix"],384)
                self.assertEqual(amounts["used"]+amounts["terminal"],amounts["confirmed"])

    def test_timings(self):
        panels = read("results.json")["panels"]
        for path in ("timing.json","timing_repeat.json"):
            clock = read(path)
            self.assertEqual(set(clock["panels"]),set(panels))
            for reg in REGIMES:
                for key in RULES:
                    t = timing(clock,reg,key)
                    self.assertGreater(t["credit"],t["own_credit"])
                    self.assertGreater(t["path"],t["credit"])
