import json
from unittest import TestCase
from .run import HERE,LIVE,lock,digest
from .report import MODES,stats,timing
from .audit import COMMON_CASES
from .stream import COST,PAIR,TWO


class Records(TestCase):
    def test_wire(self):
        data,prior = [json.loads((d/"results.json").read_bytes()) for d in (HERE,LIVE)]
        self.assertEqual(data["source"],lock())
        self.assertEqual(data["prior"],digest(prior))
        for role in ("original","exchanged"):
            panels = data[role]["observed"]["panels"]
            self.assertEqual(len(panels),17)
            for current,before in zip(panels,prior[role]["observed"]["panels"],strict=True):
                m = current["methods"]
                ref = before["methods"]["full"]
                self.assertEqual(m["full"]["total"],ref["total"])
                complete = role=="exchanged" or current is panels[0]
                self.assertEqual(set(m),set(MODES if complete else COMMON_CASES))
                for k,v in m.items():
                    b,end,low,n,denied,fails,retry,saved = v["cash"]
                    size,extra = v["setup"]
                    self.assertEqual(end,b+saved-COST[k]*n)
                    self.assertEqual(size,0 if k=="full" else 2)
                    self.assertEqual(extra,2 if k=="separate" else 0)
                    self.assertTrue(0<=low<=min(b,end))
                    self.assertEqual(n if k in ("lost","write","outage") else 0,fails)
                    self.assertEqual(n if k=="retry" else 0,retry)
                    self.assertEqual(v["sales"],ref["sales"])
                    self.assertEqual(v["support"],ref["support"])
                    self.assertEqual(v["fixed"],ref["fixed"])
                    self.assertEqual(v["prices"][0],ref["prices"][0])
                    self.assertEqual(v["prices"][1],ref["prices"][1]-saved)
                    copies = n if k in PAIR+TWO else retry
                    writes = n if k in TWO else retry
                    self.assertEqual(v["copies"],copies)
                    self.assertEqual(v["repeated"],writes)
                    self.assertEqual(v["drops"],2*n if k in ("write","outage") else
                                     n if k in ("piece","split_drop","retry","lost") else 0)
                    self.assertEqual(v["total"],[ref["total"][0]-saved+3*n+2*copies+retry+size,
                                                ref["total"][1]+n+writes+retry+extra])
                self.assertEqual(m["single"]["cash"],m["separate"]["cash"])
                self.assertEqual(m["single"]["endpoint"][::2],m["separate"]["endpoint"][::2])
                self.assertEqual(m["single"]["endpoint"][1::2],[z-1 for z in m["separate"]["endpoint"][1::2]])
                if complete:
                    for k in ("lost","write","outage"):
                        self.assertEqual(m["full"]["prices"],m[k]["prices"])
                    self.assertEqual(m["split"]["total"],m["split_drop"]["total"])
                    self.assertEqual(m["together"]["total"],m["piece"]["total"])
            self.assertEqual(stats(panels,"single")["grants"],stats(panels,"full")["grants"])

    def test_cpu(self):
        for i,name in enumerate(("time.json","time_repeat.json")):
            clock = json.loads((HERE/name).read_bytes())
            self.assertEqual(clock["reverse"],i)
            total = 0
            for role in ("original","exchanged"):
                for key in MODES:
                    rows = clock[role][key]
                    self.assertEqual(len(rows),17 if role=="exchanged" or key in COMMON_CASES else 1)
                    for r in rows:
                        self.assertEqual(r["total_cpu"],r["complete"][1]+r["child_cpu"])
                        total += r["child_cpu"]
                        self.assertLessEqual(r["desk"]["mapping"][1],r["desk"]["exchange"][1])
                    self.assertGreater(timing(rows)["instrumentation_bytes"],0)
            self.assertGreaterEqual(clock["child_cpu"],total-1000)
