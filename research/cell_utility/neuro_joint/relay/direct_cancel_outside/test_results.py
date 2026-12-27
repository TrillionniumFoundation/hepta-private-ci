from unittest import TestCase
import json
from .run import HERE,lock
from .tree import LINKS,subtree,parent


class Test(TestCase):
    def test_ledger(self):
        rec = json.loads((HERE/"results.json").read_bytes())
        old = json.loads((HERE.parent/"direct_cancel_lag/results.json").read_bytes())
        self.assertEqual(rec["source"],lock())
        self.assertEqual(rec["choice"],json.loads((HERE/"selection.json").read_bytes())["choice"])
        for tag,b in rec["choice"]["bills"].items():
            self.assertEqual(len(b["fees"]),len(LINKS))
            for key,v in b["fees"].items():
                form,s,f,m = key.split("/")
                n = b["calls"]["turns"]//int(s)
                self.assertEqual(v.get("epochs",0),n)
                misses = 0 if f=="ok" else min(1,n) if f=="first7" else n
                depth = 0
                missing = 0
                if misses:
                    node = int(f[-1])
                    missing = len(subtree(node,form))
                    while node:
                        node = parent(node,form)
                        depth += 1
                slots = 56 if m=="strict" else missing*(8-missing)
                self.assertEqual(v.get("late_slots",0),misses*slots)
                amt = 602 if m=="partial" else 28+42*(7-depth)
                self.assertEqual(v.get("wire",0),(n-misses)*644+misses*amt)
                self.assertEqual(sum(v["load"]),2*v.get("wire",0))
        for tag,row in rec["evaluation"]["panels"].items():
            prior = old["evaluation"]["panels"][tag]
            self.assertEqual(row["calls"],prior["calls"])
            for key,v in row["metrics"].items():
                form,s,f,m = key.split("/")
                if f=="ok":
                    self.assertEqual(v[1:4],[0,0,0])
                if f.startswith("off") and m=="strict":
                    self.assertEqual(v[0],0)
                if form=="tree" and m=="strict" and f in ("ok","off7","first7"):
                    e = dict(ok="timely",off7="outage",first7="once")[f]
                    base = prior["metrics"]["dense/"+s+"/"+e+"/snapshot"]
                    self.assertEqual(v[:2]+v[4:9],base)
                if m=="partial" and f in ("off7","first7"):
                    self.assertEqual(v[3],0)
                self.assertEqual(sum(v[5:8]),len(v[9:]))
                self.assertEqual(v[8],max(v[9:]))
