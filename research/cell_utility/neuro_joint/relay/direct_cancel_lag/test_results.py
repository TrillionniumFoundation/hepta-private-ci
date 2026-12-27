from unittest import TestCase
import json
from .run import HERE,lock
from .channel import TOPOLOGY,EVENTS,INTERVALS


class Test(TestCase):
    def test_ledger(self):
        rec = json.loads((HERE/"results.json").read_bytes())
        old = json.loads((HERE.parent/"direct_cancel_sync/results.json").read_bytes())
        self.assertEqual(rec["source"],lock())
        self.assertEqual(rec["choice"],json.loads((HERE/"selection.json").read_bytes())["choice"])
        for tag,b in rec["choice"]["bills"].items():
            self.assertEqual(len(b["fees"]),72)
            for key,v in b["fees"].items():
                t,s,e,m = key.split("/")
                n = b["calls"]["turns"]//int(s)
                self.assertEqual(sum(v.get(k,0) for k in ("requests","responses","receipts")),v.get("wire",0))
                self.assertEqual(sum(v.get(k,0) for k in ("applied","stale","pending","unavailable","lost_after_receipt")),8*n)
                if e=="timely":
                    self.assertEqual(v["changed"],0)
                if e=="outage":
                    self.assertEqual(v.get("wire",0),n*(326 if t=="ring" else 196))
        for tag,row in rec["evaluation"]["panels"].items():
            prior = old["evaluation"]["panels"][tag]
            self.assertEqual(row["calls"],prior["calls"])
            for key,v in row["metrics"].items():
                t,s,e,m = key.split("/")
                ref = prior["metrics"][t+"/"+s+"/status"]
                self.assertLessEqual(abs(v[0]-ref["gain"]-v[1]),1)
                if e=="timely":
                    self.assertEqual(v[0],ref["gain"])
                    self.assertEqual(v[2],ref["added"])
                if t=="dense" and e=="outage":
                    self.assertEqual(v[0],0)
                if e in ("timely","late","outage"):
                    self.assertEqual(v,row["metrics"][t+"/"+s+"/"+e+"/snapshot"])
