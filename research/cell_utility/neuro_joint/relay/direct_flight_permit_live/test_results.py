import json
from unittest import TestCase
from .run import HERE,LIVE,lock,digest
from .report import MODES,stats,timing


class Records(TestCase):
    def test_wire(self):
        data,prior = [json.loads((d/"results.json").read_bytes()) for d in (HERE,LIVE)]
        self.assertEqual(data["source"],lock())
        self.assertEqual(data["prior"],digest(prior))
        for role in ("original","exchanged"):
            panels = data[role]["observed"]["panels"]
            self.assertEqual(len(panels),17)
            errors = data[role]["observed"]["faults"]
            self.assertEqual(errors,{} if role=="original" else
                             {"abort":{"incomplete":"missing scheduler confirmation"},
                              "interrupt":{"incomplete":"missing retry order"}})
            for current,before in zip(panels,prior[role]["observed"]["panels"],strict=True):
                m = current["methods"]
                ref = before["methods"]["full"]
                self.assertEqual(m["full"]["total"],ref["total"])
                self.assertEqual(set(m),set(MODES))
                for k,v in m.items():
                    b,end,low,n,denied,fails,retry,saved = v["cash"]
                    size,extra = v["setup"]
                    self.assertEqual(end,b+saved-11*n-19*retry)
                    self.assertTrue(0<=low<=min(b,end))
                    self.assertEqual(n if k=="drop" else 0,fails)
                    self.assertEqual(n if k=="retry" else 0,retry)
                    self.assertEqual(v["sales"],ref["sales"])
                    self.assertEqual(v["support"],ref["support"])
                    self.assertEqual(v["fixed"],ref["fixed"])
                    self.assertEqual(v["prices"][0],ref["prices"][0])
                    self.assertEqual(v["prices"][1],ref["prices"][1]-saved)
                    self.assertEqual(v["total"],[ref["total"][0]-saved+3*(n+retry)+size,
                                                ref["total"][1]+n+2*retry+extra])
                self.assertEqual(m["permit"]["cash"],m["amount"]["cash"])
                self.assertEqual(m["empty"]["cash"][3],0)
                self.assertEqual(m["full"]["prices"],m["drop"]["prices"])
            self.assertEqual(stats(panels,"permit")["grants"],stats(panels,"full")["grants"])

    def test_cpu(self):
        for i,name in enumerate(("time.json","time_repeat.json")):
            clock = json.loads((HERE/name).read_bytes())
            self.assertEqual(clock["reverse"],i)
            total = 0
            for role in ("original","exchanged"):
                for key in MODES:
                    rows = clock[role][key]
                    self.assertEqual(len(rows),17)
                    for r in rows:
                        self.assertEqual(r["total_cpu"],r["complete"][1]+r["child_cpu"])
                        total += r["child_cpu"]
                        self.assertLessEqual(r["desk"]["mapping"][1],r["desk"]["exchange"][1])
                    self.assertGreater(timing(rows)["instrumentation_bytes"],0)
            self.assertGreaterEqual(clock["child_cpu"],total-1000)
