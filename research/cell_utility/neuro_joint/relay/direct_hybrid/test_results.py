from hashlib import sha256
import json
from unittest import TestCase

from ..direct_bids.bids import FIXED,PRIMARY,RESPONSE
from .lock import HERE
from .protocol import HIGH,HORIZONS,LOW,METHODS,SURCHARGE
from .report import aggregate,horizons


def read(name):
    return json.loads((HERE/name).read_text())


class Records(TestCase):
    def test_binding(self):
        data = read("results.json")
        self.assertEqual(data["source"],read("source.json"))
        self.assertEqual(data["horizons"],list(HORIZONS))
        self.assertEqual(data["methods"],{k:list(v) for k,v in METHODS.items()})
        for k,v in data["source"]["code"].items():
            self.assertEqual(v,sha256((HERE/k).read_bytes()).hexdigest())

    def test_stage(self):
        panels = read("results.json")["panels"]
        old = read("../direct_bids/results.json")["panels"]
        self.assertEqual(set(panels),set(old))
        for k,cases in panels.items():
            self.assertEqual(len(cases),8)
            for j,case in enumerate(cases):
                prior = old[k][PRIMARY][j]
                limits = case["frontier"]
                self.assertTrue(LOW<=limits["feasible"]<=limits["uniform"]<=HIGH)
                self.assertTrue(7*LOW<=limits["personal"]<=7*limits["uniform"])
                points = limits["changes"]
                self.assertEqual(points[0],[LOW,limits["low_margin"]])
                self.assertEqual(points[-1][1],limits["high_margin"])
                self.assertEqual(next(x for x,y in points if y>=0),limits["feasible"])
                for a,b in zip(points,points[1:]):
                    self.assertTrue(a[0]<b[0] and a[1]<b[1])
                for name,(reserve,forced) in METHODS.items():
                    trajectory = case["methods"][name]
                    self.assertEqual(len(trajectory["ledger"]),4)
                    balance,stop,full = 0,False,True
                    for t,s in enumerate(trajectory["ledger"]):
                        bill = s["fees"]
                        expected = prior["ledger"][t]
                        self.assertEqual(balance,s["before"])
                        self.assertEqual(stop,s["suffix"])
                        self.assertEqual(s["credit"],0 if stop else expected["credit"])
                        self.assertEqual(s["charged"],sum(bill.values()))
                        self.assertEqual(s["balance"],balance+s["credit"]+s["draw"]-s["charged"])
                        self.assertTrue(0<=s["draw"]<=s["exposure"]<=7*s["peak"]<=7*reserve)
                        if not stop:
                            self.assertEqual(s["short"],7 if forced else s["forced"])
                            self.assertEqual(bill["grant"],s["short"]*RESPONSE*int(s["take"]))
                            self.assertEqual(bill["denial"],7*RESPONSE*int(not s["take"]))
                            for stage,n in FIXED.items():
                                self.assertEqual(bill[stage],n*int(s["take"]))
                            if s["take"]:
                                self.assertFalse(s["draw"] or s["pending"])
                                if full:
                                    self.assertEqual(s["charged"],expected["charged"]+SURCHARGE*s["short"])
                            else:
                                self.assertEqual(s["charged"],bill["opening"]+7*RESPONSE)
                        else:
                            self.assertFalse(s["take"] or s["charged"])
                        balance,stop,full = s["balance"],stop or s["draw"]>0,full and s["take"]
                    self.assertEqual(full,"later" in trajectory)
                    if full:
                        self.assertEqual(trajectory["digest"],case["reference"])
                        for a in ("all","later"):
                            self.assertEqual(trajectory[a],prior[a])
                    if not forced:
                        self.assertEqual(full,reserve>=limits["feasible"])

    def test_reuse(self):
        panels = read("results.json")["panels"]
        roots = [v for rows in panels.values() for v in rows]
        self.assertEqual(len(roots),96)
        for name in METHODS:
            values,fees = aggregate(roots,name)
            self.assertEqual(values["credit"]+values["draw"],values["charged"]+values["balance"])
            self.assertEqual(values["charged"],sum(fees.values()))
            self.assertEqual(values["take"]+values["deferred"]+values["suffix"],384)
            periods = horizons(roots,name)
            for row in periods:
                self.assertEqual(row["paths"],values["full"])
                self.assertEqual(row["paid"],periods[0]["paid"]*row["waves"]//4)
                self.assertEqual(row["opening"],periods[0]["opening"]*row["waves"]//4)
                self.assertEqual(row["reserve"],row["per_wave"]*row["waves"])

    def test_clock(self):
        keys = set(read("results.json")["panels"])
        for path in ("timing.json","timing_repeat.json"):
            clock = read(path)
            self.assertEqual(set(clock["panels"]),keys)
            for p in clock["panels"].values():
                self.assertEqual(len(p["roots"]),8)
                for root in p["roots"]:
                    self.assertEqual(set(root),{"shared",*METHODS})
                    for k,v in root.items():
                        self.assertTrue(all(t>0 for t in v.values()))
