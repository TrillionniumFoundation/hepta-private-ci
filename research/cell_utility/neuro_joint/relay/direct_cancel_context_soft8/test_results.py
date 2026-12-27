from hashlib import sha256
from unittest import TestCase
import json
from .run import HERE,lock,diagonal
from .witness import (UNIT,WEIGHT,MASS,BYTE,BILL,allowance,bound,
                      terms,PRICES,MODES)
from .replay import ALL,FEATURES


class Test(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = (HERE/"audit.json").read_bytes()
        cls.audit = json.loads(cls.raw)
        cls.result = json.loads((HERE/"results.json").read_bytes())
        cls.previous = json.loads((HERE.parent/"direct_cancel_context8/results.json").read_bytes())

    def test_inputs(self):
        self.assertEqual(self.audit["source"],lock())
        self.assertEqual(self.result["audit"],sha256(self.raw).hexdigest())
        self.assertEqual(len(self.result["reports"]),2*len(PRICES)*len(ALL))
        self.assertEqual(self.audit["detail_replay"]["details"],688)
        rows = self.audit["rows"]
        self.assertEqual(len(rows),8)
        for key,row in rows.items():
            for name,grams in row["grams"].items():
                totals = list(map(sum,zip(*diagonal(grams),strict=True)))
                self.assertEqual(totals,row["points"])
                self.assertEqual(len(grams),8)
                for g in grams[:4]:
                    self.assertEqual(g[:2],g[2:])
                for count,g in zip(row["visits"][name],grams,strict=True):
                    if not count:
                        self.assertEqual(g,[[0]*4]*4)
                self.assertEqual(terms(row,"carry")-allowance(row,"carry"),
                                 (BILL-14)*BYTE*row["panels"])

    def test_bounds(self):
        rows = self.audit["rows"]
        reports = self.result["reports"]
        for name,entry in reports.items():
            scope,price,feature = name.split("/")
            hard = entry["hard"]
            keys = hard["keys"]
            self.assertEqual(keys,sorted(k for k in rows if scope=="all" or "side" not in k))
            if feature in FEATURES:
                self.assertEqual(hard,self.previous["reports"][name])
            if price=="free":
                self.assertEqual(entry,reports[scope+"/matched/"+feature])
            frames = [(allowance(rows[k],price),rows[k]["grams"][feature]) for k in keys]
            for mode in MODES:
                r = entry[mode]
                self.assertEqual(r,bound(frames,mode,r["weights"],r["pressure"]))
                self.assertEqual(r["lower"],min(r["margins"]))
                self.assertLessEqual(MASS*r["lower"],r["upper"])
                self.assertTrue(all(v>=0 for v in r["dividends"]))
            self.assertLessEqual(min(v+d for v,d in zip(entry["sample"]["margins"],
                                entry["sample"]["dividends"],strict=True))*MASS,entry["average"]["upper"])
            due = []
            for k,v in zip(keys,hard["margins"],strict=True):
                offset = allowance(rows[k],price)-terms(rows[k],price)
                due.append(v+offset)
            self.assertLessEqual(min(due)*WEIGHT**2*MASS,entry["sample"]["upper"])
            if scope=="all":
                aggregate = reports["combined/"+price+"/"+feature]
                for mode in MODES:
                    self.assertLessEqual(entry[mode]["lower"]*MASS,aggregate[mode]["upper"])
