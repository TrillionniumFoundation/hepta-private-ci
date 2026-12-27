import json
from unittest import TestCase
from .run import HERE,lock
from .ledger import BASES,SCHEDULES,BYTE,should_post,separate


class Test(TestCase):
    def test_all(self):
        result = json.loads((HERE/"results.json").read_bytes())
        self.assertEqual(result["source"],lock())
        scenarios = result["scenarios"]
        self.assertEqual(len(scenarios),8)
        for name,v in scenarios.items():
            if name.endswith("/combined"):
                continue
            t = v["rounds"]
            for b in BASES:
                plans = v["alternatives"][b]
                for m in SCHEDULES:
                    n = sum(should_post(m,k,t) for k in range(1,t+1))
                    item = plans[m]
                    self.assertEqual((item["messages"],item["extra"]),(14*n,336*n))
                    self.assertEqual(item["total"],plans["never"]["total"]-BYTE*336*n)
                    self.assertEqual(item["total"],sum(item["final"]))
                    self.assertEqual(item["realized"],sum(item["needed"]))
                    self.assertLessEqual(item["pooled"],item["realized"])
                    self.assertLessEqual(item["realized"],item["safe"])
                    self.assertEqual(item["topup"],sum(max(-w,0) for w in item["final"]))
                    self.assertEqual(item["min_external"],max(0,-item["total"]))
                    for first,need,limit in zip(item["first_negative"],item["needed"],
                                                 item["conservative"],strict=True):
                        self.assertEqual(first is None,need==0)
                        self.assertLessEqual(need,limit)
                    if m!="never":
                        self.assertEqual(item["topup"],item["min_external"])

    def test_panels(self):
        rows = json.loads((HERE/"results.json").read_bytes())["scenarios"]
        for order in ("fixed","reverse"):
            for b in BASES:
                for s in SCHEDULES:
                    def value(k):
                        return rows[order+"/"+k]["alternatives"][b][s]
                    self.assertEqual(value("combined"),separate([value("side0"),value("side1")]))
